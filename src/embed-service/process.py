from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_community.document_loaders.csv_loader import CSVLoader
from langchain_community.embeddings import BedrockEmbeddings
from langchain.schema import Document

import logging
from awsaoss import create_document, delete_document

logger  = logging.getLogger(__name__)


def handle_file_create(opensearch, file_path, file_inode, config):
    documents = extract_document_from_file(file_path, file_inode, config)
    if not documents:
        logger.warning(f"No documents extracted from {file_path}. Skipping indexing.")
        return
    logger.info(f"Indexing documents from {file_path} into OpenSearch")
    embeddings = BedrockEmbeddings(
        model_id=config["bedrock_model"],
        region_name=config["aws_region"])

    create_document(documents,embeddings, opensearch,config)

    logger.info(f"Indexed documents from {file_path}")


def handle_file_delete(opensearch, file_inode, config):
    delete_document(opensearch, file_inode, config)

def load_file_for_langchain(file_path):
    ext = file_path.lower().split('.')[-1]
    if ext == "pdf":
        return PyPDFLoader(file_path)
    elif ext == "csv":
        return CSVLoader(file_path)
    elif ext == "txt":
        return TextLoader(file_path)
    else:
        logger.info(f"Unsupported file type: {ext} loading as text")
        return TextLoader(file_path)

def extract_document_from_file(file_path,file_inode,config):
    splitter = RecursiveCharacterTextSplitter(chunk_size=config['chunk_size'], chunk_overlap=config['chunk_overlap'])
    split_docs = splitter.split_documents(load_file_for_langchain(file_path).load())
    logger.info(f"Split file {file_path} into {len(split_docs)} documents")

    # Extend metadata for each document
    extended_docs = []
    for doc in split_docs:
        extended_metadata = {
            "inode": file_inode,
            "loc": doc.metadata.get("loc"),
            "source": doc.metadata.get("source")
        }
        extended_docs.append(Document(page_content=doc.page_content, metadata=extended_metadata))
    return extended_docs
    