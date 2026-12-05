from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langchain_core.documents import Document
import asyncio
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from RAG_system.retriever_hybrid import hybrid_retriever
from RAG_system.reranker_rerank import reranker

class RagState(TypedDict):
    query : str
    documents : list[Document]


async def retrieve(state : RagState):
    docs = await hybrid_retriever.ainvoke(state['query'])
    return {'documents':docs}

async def rerank(state : RagState):
    docs = await reranker.acompress_documents(
        documents=state['documents'],
        query=state['query']
    )

    return {'documents' : list(docs)[:3]}

rag_builder = StateGraph(RagState)

rag_builder.add_node("retrieve", retrieve)
rag_builder.add_node("rerank", rerank)

rag_builder.add_edge(START,"retrieve")
rag_builder.add_edge("retrieve","rerank")
rag_builder.add_edge("rerank",END)

rag_subgraph = rag_builder.compile()
