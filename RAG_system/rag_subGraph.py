from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langchain_core.documents import Document
import asyncio
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from RAG_system.retriever_hybrid import hybrid_retriever
from RAG_system.reranker_rerank import reranker
from langsmith import traceable, get_current_run_tree

class RagState(TypedDict):
    query : str
    documents : list[Document]


@traceable(name="Hybrid Retrieval")
async def retrieve(state : RagState):
    docs = await hybrid_retriever.ainvoke(state['query'])
    run = get_current_run_tree()
    if run:
        run.add_metadata({
            "dense_weight": hybrid_retriever.weights[0],
            "bm25_weight": hybrid_retriever.weights[1],
            "total_documents_retrieved": len(docs)
        })
    return {'documents':docs}

@traceable(name="Cohere Reranking")
async def rerank(state : RagState):
    docs = await reranker.acompress_documents(
        documents=state['documents'],
        query=state['query'])

    reranked_docs = list(docs)[:2]
    run = get_current_run_tree()
    if run:
        run.add_metadata({
            "total_retrieved_documents": len(state["documents"]),
            "reranked_documents": len(reranked_docs)
        })


    return {'documents' : reranked_docs}

rag_builder = StateGraph(RagState)

rag_builder.add_node("retrieve", retrieve)
rag_builder.add_node("rerank", rerank)

rag_builder.add_edge(START,"retrieve")
rag_builder.add_edge("retrieve","rerank")
rag_builder.add_edge("rerank",END)

rag_subgraph = rag_builder.compile()
