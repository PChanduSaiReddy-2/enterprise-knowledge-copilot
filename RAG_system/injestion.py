from langchain_community.document_loaders import (
    DirectoryLoader,
    TextLoader
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv
from uuid import uuid4
from config.models import models
from collections import defaultdict
from pathlib import Path

load_dotenv()

DATA_PATH = "D:/Projects_Agents/RAG Project/Enterprise Knowledge Copilot/Business_documents/BluePeak _Solutions"
DB_PATH = "./chroma_db"

loader = DirectoryLoader(
    path=str(DATA_PATH),
    glob="**/*.md",
    loader_cls=TextLoader,
    loader_kwargs={"encoding": "utf-8"},
    exclude=["**/README.md"]
)

documents = loader.load()

print("Documents loaded:", len(documents))

splitter = RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=130,
    add_start_index=True
)
chunks = splitter.split_documents(documents)
print("Total chunks:", len(chunks))

chunk_counts = defaultdict(int)

for chunk in chunks:
    source = Path(chunk.metadata["source"])
    document_id = source.stem
    chunk_counts[document_id]+=1
    chunk.metadata["source"] = source.name
    chunk.metadata["chunk_id"] = (
        f"{document_id}_{chunk_counts[document_id]:03d}"
    )


embeddings = models.embeddings

vector_store = Chroma.from_documents(
    documents=chunks,
    embedding=embeddings,
    persist_directory=str(DB_PATH),
    collection_name="business_knowledge",
    ids=[chunk.metadata["chunk_id"] for chunk in chunks]
)

print("Vector store created successfully!")