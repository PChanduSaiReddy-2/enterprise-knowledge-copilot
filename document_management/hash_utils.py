import hashlib
import json

def generate_document_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def generate_chunk_hash(content: str) -> str:
    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


def generate_indexing_hash(
    embedding_model: str,
    chunk_size: int,
    chunk_overlap: int,
    chunking_strategy: str = "markdown_header",
    pipeline_version: int = 1
) -> str:

    config = {
        "embedding_model": embedding_model,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "chunking_strategy": chunking_strategy,
        "pipeline_version": pipeline_version
    }

    config_string = json.dumps(
        config,
        sort_keys=True
    )

    return hashlib.sha256(
        config_string.encode("utf-8")
    ).hexdigest()