import boto3
import json
from opensearchpy import OpenSearch, RequestsHttpConnection

from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_aws import ChatBedrockConverse
from langchain_aws.llms import SagemakerEndpoint
from langchain_aws.llms.sagemaker_endpoint import LLMContentHandler
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.output_parsers import StrOutputParser
from langchain.chains import create_history_aware_retriever, create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_community.embeddings import BedrockEmbeddings
from langchain_community.chat_message_histories import DynamoDBChatMessageHistory
from langchain_community.vectorstores import OpenSearchVectorSearch
from requests_aws4auth import AWS4Auth
from botocore.session import Session

# from pydantic.v1 import BaseModel
import logging

hashed_data = None
logger  = logging.getLogger(__name__)


class SimpleContentHandler(LLMContentHandler):
    content_type = "application/json"
    accepts = "application/json"

    def transform_input(self, prompt: str, model_kwargs: dict) -> bytes:
        payload = {
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": model_kwargs.get("max_tokens", 120),
            "attempt_reconstruction": model_kwargs.get("attempt_reconstruction", True)
        }
        return json.dumps(payload).encode("utf-8")
    
    def transform_output(self, output: bytes):
        global hashed_data
        if hasattr(output, "read"):
            output = output.read()
        response = json.loads(output.decode("utf-8"))
        # The content is a list of strings; join or return the first element
        if isinstance(response, dict) and "content" in response:
            # Return the first string in the content list, or join all if needed
            hashed_data = response.get("attempted_reconstruction", None)

            return response["content"][0] if response["content"] else ""
        return ""

class OpenSearchChat:
    def __init__(self,session_id,collection_name,region='us-east-1'):
        self.region = region
        self.bedrock_client = boto3.client(service_name='bedrock-runtime', region_name=region)
        self.bedrock_agent = boto3.client(service_name='bedrock-agent-runtime', region_name=region)

        credentials = Session().get_credentials()
        self.awsauth = AWS4Auth(region=region, service='aoss',
                    refreshable_credentials=credentials)
        self.session_id = session_id

        endpoint = collection_name
        self.port = 9200
        self.auth = ('admin', 'admin')  
        logger.info(f"Connecting to OpenSearch at {endpoint}")
        
        self.opensearch_client = OpenSearch(
            hosts=[{"host": endpoint, "port": self.port}],
            http_auth=self.auth,
            use_ssl=True,
            verify_certs=False
        )
        self.doc_url = []

    def bedrock_parse_chain(self, chain,prompt):
        
        response = chain.stream(
            {"input": prompt,"return_source_documents": True},
            config={"configurable": {"session_id": self.session_id}},
            )
        self.doc_url = []

        for chunk in response:
            for key in chunk:
                if key == 'answer':
                    yield(chunk[key])
                if key == 'context':
                    for doc in chunk[key]:
                        if 'source' in doc.metadata:
                            self.doc_url.append(doc.metadata['source'])
                        else:
                            self.doc_url.append(doc.metadata['url'])
        return response
    
    def set_prompt(self,context):
        
        ### Contextualize question ###
        contextualize_q_system_prompt = (
            "Given a chat history and the latest user question "
            "which might reference context in the chat history, "
            "formulate a standalone question which can be understood "
            "without the chat history. Do NOT answer the question, "
            "just reformulate it if needed and otherwise return it as is."
        )
        contextualize_q_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", contextualize_q_system_prompt),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
            ]
        )

        if context:
            # Answer question ###
            system_prompt = (
                "You are an assistant for question-answering tasks. "
                "Use the following pieces of retrieved context to answer "
                "the question. If you don't know the answer, say that you "
                "don't know. Use three paragraphs maximum and keep the "
                "answer concise."
                "\n\n"
                "{context}"
            )
        else:
            system_prompt = (
                "You are an assistant for question-answering tasks. "
                "If you don't know the answer, say that you "
                "don't know. Use three paragraphs maximum and keep the "
                "answer concise."
                "\n\n"
            )

        qa_prompt = ChatPromptTemplate.from_messages(
            [
                ("system", system_prompt),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
            ]
        )
        return qa_prompt,contextualize_q_prompt
    def bedrock_chain(self,bedrock_model_id, model_kwargs):
        
        qa_prompt, contextualize_q_prompt = self.set_prompt(context=False)

        llm = ChatBedrockConverse(
            model=bedrock_model_id,
            max_tokens=model_kwargs['max_tokens'],
            temperature=model_kwargs['temperature'],
            top_p=model_kwargs['top_p'],
            region_name=self.region
        )
        chain = qa_prompt | llm | StrOutputParser()
        conversational_rag_chain = RunnableWithMessageHistory(
            chain,
            lambda session_id: DynamoDBChatMessageHistory(
                table_name='SessionTable',
                session_id=self.session_id,
                boto3_session=boto3.Session(region_name=self.region)),
            input_messages_key="input",
            history_messages_key="chat_history",
            output_messages_key="answer"
            )
        return conversational_rag_chain
    
    def bedrock_rag_chain(self,bedrock_embedding_model_id, bedrock_model_id, model_kwargs):
        bedrock_embeddings = BedrockEmbeddings(model_id=bedrock_embedding_model_id,
                                client=self.bedrock_client)

        qa_prompt, contextualize_q_prompt = self.set_prompt(context=True)
        opensearch = OpenSearchVectorSearch(
            index_name="fsxnindex",
            embedding_function=bedrock_embeddings,
            opensearch_url=f"https://{self.opensearch_client.transport.hosts[0]['host']}:{self.port}",
            http_auth=self.auth,
            use_ssl=True,
            verify_certs=False,
            vector_field="vector_field",
            text_field="text",
            metadata_field="metadata"
        )


        llm = ChatBedrockConverse(
            model=bedrock_model_id,
            max_tokens=model_kwargs['max_tokens'],
            temperature=model_kwargs['temperature'],
            top_p=model_kwargs['top_p'],
            region_name=self.region
        )

        history_aware_retriever = create_history_aware_retriever(
            llm, opensearch.as_retriever(return_source_documents=True), contextualize_q_prompt
        )
   
        question_answer_chain = create_stuff_documents_chain(llm, qa_prompt) 
        rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)
        conversational_rag_chain = RunnableWithMessageHistory(
            rag_chain,
            lambda session_id: DynamoDBChatMessageHistory(
                table_name='SessionTable',
                session_id=self.session_id,
                boto3_session=boto3.Session(region_name=self.region)),
            input_messages_key="input",
            history_messages_key="chat_history",
            output_messages_key="answer"
            )
        return conversational_rag_chain