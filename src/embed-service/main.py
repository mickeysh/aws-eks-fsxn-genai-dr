import streamlit as st
import logging
import uuid
import time
import boto3
from scan import scan
from jsonschema import validate
import io
import random
from awsaoss import get_opensearch_client, create_vector_index
from awsbedrock import get_embedding_dimension

parms_schema = {
    "type": "object",
    "properties": {
        "scan_path": {"type": "string"},
        "scan_interval": {"type": "integer", "minimum": 1, "maximum": 60},
        "db_path": {"type": "string"},
        "db_name": {"type": "string"},
        "aws_region": {"type": "string"},
        "bedrock_model": {"type": "string"},
        "aoss_collection": {"type": "string"},
        "aoss_index": {"type": "string"},
        "chunk_size": {"type": "integer", "minimum": 1, "maximum": 10000},
        "chunk_overlap": {"type": "integer", "minimum": 0, "maximum": 1000},
    },
    "required": ["scan_path","scan_interval","db_path","db_name","aws_region","bedrock_model","aoss_collection","aoss_index", "chunk_size", "chunk_overlap"]
}

class StreamlitLogHandler(logging.Handler):
    def __init__(self, text_area):
        super().__init__()
        self.text_area = text_area
        self.log_stream = io.StringIO()
        self.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

    def emit(self, record):
        msg = self.format(record)
        self.log_stream.write(msg + '\n')
        self.text_area.text(self.log_stream.getvalue())

# Create a placeholder for the logs in Streamlit
log_placeholder = st.empty()

# Get the root logger
logger = logging.getLogger()
logger.setLevel(logging.INFO) # Set desired logging level (e.g., DEBUG, INFO)

# Add the custom handler to the root logger
handler = StreamlitLogHandler(log_placeholder)
logger.addHandler(handler)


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
    

def main():

    logger.info("Starting configuration input")

    region = "us-west-2"
    # Side panel for user input
    with st.sidebar:
        st.header("Input Parameters")
        regions = get_aws_regions(region)

        aws_region = st.selectbox("AWS Region", regions,index=None) if regions else st.sidebar.text_input("AWS Region")
        bedrock_models = get_bedrock_embedding_models(aws_region) if aws_region else []
        bedrock_model = st.selectbox("Bedrock Embedding Model", bedrock_models) if bedrock_models else st.text_input("Bedrock Embedding Model",disabled=True, placeholder="No models available, select a region first")
        
        aoss_collections = get_aoss_collections(aws_region) if aws_region else []
        aoss_collection = st.selectbox("AWS OpenSearch serverless collection", aoss_collections, index=None) if aoss_collections else st.text_input("AWS OpenSearch serverless collection", disabled=True, placeholder="No collections available, select a region first")

        scan_path = st.text_input("Scan Path (Directory to scan for files)", value="./embed")
        scan_interval = st.number_input("Scan Interval (minutes)", min_value=1, value=5, step=1)

        with st.expander("Advanced Settings"):
            db_name = st.text_input("File changes database name",value="scan.db")
            db_path = st.text_input("File changes database path",value="db")
            aoss_index = st.text_input("AOSS Index Name", value="fsxnindex")
            chunk_size = st.number_input("Chunk Size", min_value=1, max_value=10000, value=1000, step=100)
            chunk_overlap = st.number_input("Chunk Overlap", min_value=0, max_value=1000, value=100, step=10)

        config = {
            "aws_region": aws_region,
            "bedrock_model": bedrock_model,
            "scan_path": scan_path,
            "scan_interval": scan_interval,
            "db_name": db_name,
            "db_path": db_path,
            "aoss_collection": aoss_collection,
            "aoss_index": aoss_index,
            "chunk_size": chunk_size, 
            "chunk_overlap": chunk_overlap
        }


        if "scanning" not in st.session_state:
            st.session_state.scanning = False

        if st.button("Run Scan"):
            st.session_state.scanning = True

        if st.button("Stop Scan"):
            st.session_state.scanning = False

        # if st.button("Run Scan"):
        #     try: 
        #         validate(instance=config, schema=parms_schema)
        #         logger.info(config)
        #     except Exception as e:
        #         st.error(f"Invalid configuration: {e.message}")
        #     scan_id = str(uuid.uuid4())
        #     bedrock = boto3.client("bedrock-runtime", region_name=config["aws_region"])
        #     embedding_dim = get_embedding_dimension(bedrock, config["bedrock_model"])
        #     opensearch_client = get_opensearch_client(config)
        #     create_vector_index(opensearch_client, config["aoss_index"], embedding_dim)


        #     scan(scan_id, opensearch_client, config)
    if st.session_state.scanning:
        st.success("Scan running. Click 'Stop Scan' to stop.")
        try:
            validate(instance=config, schema=parms_schema)
            logger.info(config)
        except Exception as e:
            st.error(f"Invalid configuration: {e.message}")
            st.session_state.scanning = False
            return

        bedrock = boto3.client("bedrock-runtime", region_name=config["aws_region"])
        embedding_dim = get_embedding_dimension(bedrock, config["bedrock_model"])
        opensearch_client = get_opensearch_client(config)
        create_vector_index(opensearch_client, config["aoss_index"], embedding_dim)

        while st.session_state.scanning:
            scan_id = str(uuid.uuid4())
            scan(scan_id, opensearch_client, config)
            for i in range(int(scan_interval * 60)):
                if not st.session_state.scanning:
                    st.info("Scan stopped.")
                    break
                time.sleep(1)
            st.rerun() 


if __name__ == "__main__":
    main()