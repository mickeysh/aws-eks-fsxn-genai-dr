import boto3
import streamlit as st
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
import logging
import random
from pathlib import Path
from config import config
from awsbedrock import OpenSearchChat

logger = logging.getLogger()
logger.setLevel(logging.INFO) 

INIT_MESSAGE = {"role": "assistant",
                "content": "Hi! I'm your ONTAP chat assistant. I can help you with quries on your FSxN data. \n What would you like to know?",
                "documents": [],
                "attempted_reconstruction": ""}


def new_chat() -> None:
    st.session_state["sessionId"] = str(random.randint(1, 1000000))
    st.session_state["messages"] = [INIT_MESSAGE]
    st.session_state["langchain_messages"] = []

def set_page_config() -> None:
    st.set_page_config(page_title="🤖 Chat with your FSxN data", layout="wide")
    st.title("🤖 Chat with your FSxN data")

def get_aws_regions(region):
    try:
        ec2 = boto3.client("ec2", region_name=region)  # Default region for EC2 client
        regions = ec2.describe_regions(AllRegions=True,Filters=[{'Name':'opt-in-status','Values': ['opt-in-not-required']}])
        return sorted([r["RegionName"] for r in regions["Regions"]])
    except Exception as e:
        logger.error(f"Error fetching AWS regions: {e}")
        return []

def get_bedrock_embedding_models(region):
    try:
        bedrock = boto3.client("bedrock", region_name=region)
        response = bedrock.list_foundation_models(
            byOutputModality="EMBEDDING",
            byProvider="amazon"
        )
        # Extract model IDs or names
        models = [
            m["modelId"]
            for m in response.get("modelSummaries", [])
            if "inputModalities" in m and m["inputModalities"] == ["TEXT"]
        ]
        return sorted(models)
    except Exception as e:
        logger.error(f"Error fetching Bedrock embedding models: {e}")
        return []

def get_aoss_collections(region):
    try:
        client = boto3.client("opensearchserverless", region_name=region)
        response = client.list_collections()
        collections = [c["name"] for c in response.get("collectionSummaries", [])]
        return sorted(collections)
    except Exception as e:
        logger.error(f"Error fetching AOSS collections: {e}")
        return []
    
def init_sidebar():
    with st.sidebar:
        region = "us-west-2"
        regions = get_aws_regions(region)

        aws_region = st.selectbox("AWS Region", regions,index=None) if regions else st.sidebar.text_input("AWS Region")
        bedrock_models = get_bedrock_embedding_models(aws_region) if aws_region else []
        embedding_model = st.selectbox("Bedrock Embedding Model", bedrock_models) if bedrock_models else st.text_input("Bedrock Embedding Model",disabled=True, placeholder="No models available, select a region first")
        
        aoss_collections = get_aoss_collections(aws_region) if aws_region else []
        aoss_collection = st.selectbox("AWS OpenSearch serverless collection", aoss_collections, index=None) if aoss_collections else st.text_input("AWS OpenSearch serverless collection", disabled=True, placeholder="No collections available, select a region first")

        inference_model = st.selectbox(
            'Model',
            list(config["models"].keys()),
            key=f"{st.session_state['sessionId']}_Model_Id",
        )

        st.session_state["model_name"] = inference_model

        model_config = config["models"][inference_model]  
        with st.expander("Inference Parameters"):
            model_kwargs = {}
            for parms in model_config["inf_params"]:
                globals()[parms] = st.slider(
                    parms,
                    min_value=model_config["inf_params"][parms]["min"],
                    max_value=model_config["inf_params"][parms]["max"],
                    value=model_config["inf_params"][parms]["default"],
                    step=model_config["inf_params"][parms]["step"],
                    key=f"{st.session_state['sessionId']}_{parms}"
                )
                model_kwargs[parms] = globals()[parms]
    return embedding_model, config["models"][inference_model]["model_id"] ,model_kwargs, aws_region, aoss_collection

def main():
    set_page_config()

    logger.info("Starting configuration input")
    if "sessionId" not in st.session_state:
        st.session_state["sessionId"] = str(random.randint(1, 1000000))

    embedding_model, inference_model, model_kwargs, aws_region, aoss_collection = init_sidebar()

    if "messages" not in st.session_state:
        st.session_state.messages = []
        st.session_state["messages"] = [INIT_MESSAGE]
    

    for message in st.session_state.messages:
        if message["role"] == "human":
            with st.chat_message("human"):
                st.markdown(message["content"])
        else:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message["documents"]:
                    with st.expander("Sources"):
                        for source in set(message["documents"]):
                            st.write(f"Source: {str(source)}")

    # User-provided prompt
    prompt = st.chat_input()

    if prompt:
        with st.chat_message("user"):
            st.markdown(prompt)
        # Add user message to chat history
        st.session_state.messages.append({"role": "user", "content": prompt, "documents": [],})
        
        opensearch_rag = OpenSearchChat(st.session_state["sessionId"], "vector-cluster",aws_region)

        conversation = opensearch_rag.bedrock_rag_chain(embedding_model, inference_model, model_kwargs)
        # Add assistant message to chat history
        if conversation is not None:
            with st.chat_message("assistant"):
                response = st.write_stream(opensearch_rag.bedrock_parse_chain(conversation, prompt))
                with st.expander("Sources"):
                    for source in set(opensearch_rag.doc_url):
                        st.write(f"Source: {str(source)}")
                st.session_state.messages.append({"role": "assistant", "content": response, "documents": opensearch_rag.doc_url})

if __name__ == "__main__":
    main()

