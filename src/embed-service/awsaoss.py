import boto3
import logging
from opensearchpy import OpenSearch, RequestsHttpConnection
from requests_aws4auth import AWS4Auth
from botocore.session import Session

from langchain_community.vectorstores import OpenSearchVectorSearch
from langchain.schema import Document

logger  = logging.getLogger(__name__)
def get_awsauth(config):
    credentials = Session().get_credentials()
    awsauth = AWS4Auth(region=config['aws_region'], service='aoss',
                    refreshable_credentials=credentials)
    return awsauth

def create_vector_index(opensearch, index, embedding_dim):
    # Check if index exists
    if opensearch.indices.exists(index=index):
        index_embedding_field = opensearch.indices.get_mapping(index=index,filter_path="**.embedding")
        if index_embedding_field and "embedding" in index_embedding_field.get(index, {}).get("mappings", {}).get("properties", {}):
            existing_dim = index_embedding_field[index]["mappings"]["properties"]["embedding"]["dimension"]
            if existing_dim != embedding_dim:
                logger.warning(f"Index '{index}' already exists with dimension {existing_dim}, but expected {embedding_dim}.")
                opensearch.indices.delete(index=index)
                logger.info(f"Deleted index '{index}' to recreate with correct dimension.")
    if not opensearch.indices.exists(index=index):
        logger.info(f"Index '{index}' does not exist, creating it with vector mapping")
        # Create index with vector mapping
        body = {
            "settings": {
                "index": {
                    "knn": True,
                    "knn.algo_param.ef_search": 512  # The size of the dynamic list used during k-NN searches. Higher values result in more accurate but slower searches
                }
            },
            "mappings": {
                "dynamic_templates": [
                    {
                        "metadata.*": {
                            "match_mapping_type": "string",
                            "mapping": {
                                "type": "keyword"
                            }
                        }
                    },
                    {
                        "metadata.loc": {
                            "match_mapping_type": "object",
                            "mapping": {
                                "type": "object"
                            }
                        }
                    }
                ],
                "properties": {
                    "vector_field": {
                        "type": "knn_vector",
                        "dimension": embedding_dim,
                        "method": {
                            "name": "hnsw",  # Vector search collections only support the HNSW algorithm with Faiss
                            "engine": "faiss",
                            "space_type": "l2",  # The space type used to calculate the distance/similarity between vectors
                            "parameters": {
                                "ef_construction": 512,  # The size of the dynamic list used during k-NN graph creation
                                "m": 16
                            }
                        }
                    },
                    "metadata": {"type": "object"},  # Metadata can be any additional information you want to store
                    "text": {"type": "text"}
                }
            }
        }
        opensearch.indices.create(index=index, body=body)
        logger.info(f"Created OpenSearch vector index '{index}' with dimension {embedding_dim}")

def get_opensearch_client(config):
    # client = boto3.client('opensearchserverless', region_name=config['aws_region'])
    # resp = client.list_collections(
    #     collectionFilters={"name": config["aoss_collection"]}
    # )
    # if not resp["collectionSummaries"]:
    #     raise ValueError(f"Collection {config['aoss_collection']} not found in region {config['aws_region']}")
    
    # endpoint = f"{resp['collectionSummaries'][0]['id']}.{config['aws_region']}.aoss.amazonaws.com"
    # logger.info(f"Connecting to OpenSearch at {endpoint}")
    # awsauth = get_awsauth(config)
    endpoint = "vector-cluster"
    port = 9200
    auth = ('admin', 'admin')  
    return OpenSearch(
        hosts=[{"host": endpoint, "port": port}],
        http_auth=auth,
        use_ssl=True,
        verify_certs=False
    )

def create_document(documents, embeddings, opensearch, config):
    
    # awsauth = get_awsauth(config)
    auth = ('admin', 'admin')  
    OpenSearchVectorSearch.from_documents(
        documents,
        embeddings,
        opensearch_url = f"https://{opensearch.transport.hosts[0]['host']}:9200",
        http_auth=auth,
        use_ssl=True,
        verify_certs=False,
        bulk_size=1000,
        index_name=config["aoss_index"],
        text_field="text",
        metadata_field="metadata",
        vector_field="vector_field"
    )

def delete_document(opensearch, file_inode, config):
    logger.info(f"Deleting file {file_inode} documents")

    # Collect all IDs to delete
    ids_to_delete = list(stream_file_ids(opensearch, config, file_inode))
    if not ids_to_delete:
        logger.info("No documents found to delete.")
        return {"deleted": 0, "failed": 0}

    actions = [
        {"delete": {"_index": config['aoss_index'], "_id": doc_id}}
        for doc_id in ids_to_delete
    ]

    # Use the bulk helper to delete documents
    response = opensearch.bulk(body=actions)
    errors = response.get("errors", False)
    items = response.get("items", [])
    failed = sum(1 for item in items if "delete" in item and item["delete"].get("error"))
    deleted = sum(1 for item in items if "delete" in item and not item["delete"].get("error"))

    if errors or failed > 0:
        logger.error(f"Failed to delete {failed} documents")
    else:
        logger.info(f"Deleted {deleted} documents")


def stream_file_ids(opensearch, config, file_inode):
    has_next = True
    current_page = 0
    OPEN_SEARCH_PAGE_SIZE = 1000
    while has_next:
        response = opensearch.search(
            index=config["aoss_index"],
            body={
                "query": {
                    "term": {
                        "metadata.inode": file_inode
                    }
                },
                "fields": ["_id"],
                "_source": False,
                "from": current_page * OPEN_SEARCH_PAGE_SIZE,
                "size": OPEN_SEARCH_PAGE_SIZE
            }
        )

        if response.get("status", 200) != 200:
            raise RuntimeError(f"Failed to search index {config['aoss_index']}")

        hits = response["hits"]["hits"]
        for hit in hits:
            yield hit["_id"]

        has_next = len(hits) == OPEN_SEARCH_PAGE_SIZE
        current_page += 1

