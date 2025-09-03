import logging
import json

logger  = logging.getLogger(__name__)


def get_embedding_dimension(bedrock, model_id):
    try:
        # Prepare the payload
        payload = {
            "inputText": "Hello, world!"  # Sample input text
        }

        # Invoke the model
        response = bedrock.invoke_model(
            modelId=model_id,
            body=json.dumps(payload),
            contentType='application/json'
        )

        response_body = json.loads(response['body'].read())
        embedding = response_body['embedding']
        num_dimensions = len(embedding)
        logging.info(f"Embedding dimension: {num_dimensions}")
        return num_dimensions
    except Exception as e:
        logger.warning("Falling back to default embedding dimension (e.g., 1536)")
        return 1536  # fallback, adjust as needed