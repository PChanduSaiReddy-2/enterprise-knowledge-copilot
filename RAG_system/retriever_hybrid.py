from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from langchain_chroma import Chroma
from config.models import models
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "chroma_db"

embedding_fxn=models.embeddings

vector_store = Chroma(
    persist_directory=str(DB_PATH),
    embedding_function=embedding_fxn,
    collection_name="business_knowledge"
)
# data = vector_store.get(
#     include=["documents", "metadatas"]
# )
# print("Total chunks:", data['metadatas'][0])

dense_retriever = vector_store.as_retriever(
    search_type="similarity",
    search_kwargs={"k":6}
)

data = vector_store.get(
    include=["documents","metadatas"]
)

chunks=[
    Document(page_content=text, metadata=metadata or {})
    for text, metadata in zip(
        data['documents'],
        data['metadatas']
    )
]

bm25_retriever = BM25Retriever.from_documents(chunks)
bm25_retriever.k = 6

hybrid_retriever = EnsembleRetriever(
    retrievers=[dense_retriever, bm25_retriever],
    weights=[0.65,0.35],
    c=60
)