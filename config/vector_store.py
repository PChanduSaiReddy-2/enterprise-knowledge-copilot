from pathlib import Path
from langchain_chroma import Chroma
from config.models import models

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "chroma_db_managed"

COLLECTION_NAME = "business_knowledge"

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

EMBEDDING_MODEL = models.embeddings.model_name

vector_store = Chroma(
    collection_name=COLLECTION_NAME,
    embedding_function=models.embeddings,
    persist_directory=str(DB_PATH)
)