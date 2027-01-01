from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langchain_core.documents import Document
import asyncio
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document
from RAG_system.retriever_hybrid import hybrid_retriever
import logging
from typing import NotRequired
from RAG_system.reranker_rerank import reranker
from langsmith import traceable, get_current_run_tree
from pydantic import BaseModel, Field
from langchain_core.messages import (
    HumanMessage,
    SystemMessage
)
from uuid import UUID
from typing import NotRequired
from config.models import models
from prompts import RETRIEVAL_EVALUATION_PROMPT
import json
import logging

logger = logging.getLogger(__name__)
RERANK_THRESHOLD = 0.0
MAX_RETRIEVAL_RETRIES = 1



class RagState(TypedDict):
    query : str
    documents : list[Document]
    top_k : int
    user_id : UUID


@traceable(name="Authorized Hybrid Retrieval")
async def retrieve(state: RagState):

    docs = await hybrid_retriever.ainvoke(
        query=state["query"],
        user_id=state["user_id"]
    )
    run = get_current_run_tree()
    if run:

        run.add_metadata({
            "total_documents_retrieved": len(docs),
            "dense_weight": hybrid_retriever.weights[0],
            "bm25_weight": hybrid_retriever.weights[1],
            "authorization_applied": True
        })

    return {
        "documents": docs
    }


@traceable(name="Cohere Reranking")
async def rerank(state : RagState):

    documents = state["documents"]
    top_k = state["top_k"]

    if not documents:
        return {"documents": []}

    docs = await reranker.acompress_documents(
        documents=state["documents"],
        query=state["query"]
    )

    reranked_docs = list(docs)
    relevant_docs = []
    scores = []

    for doc in reranked_docs:
        score = doc.metadata.get("relevance_score")
        if score is None:
            logger.warning("missing reranking score")
            continue
        score = float(score)
        scores.append(score)

        logger.info(
            "Chunk ID: %s | Relevance Score: %.5f",
            doc.metadata.get("chunk_id"),
            score
        )

        if score >= RERANK_THRESHOLD:
            relevant_docs.append(doc)

    final_docs = relevant_docs[:top_k]

    run = get_current_run_tree()

    if run:
        run.add_metadata({
            "requested_top_k": top_k,
            "rerank_threshold": RERANK_THRESHOLD,
            "total_retrieved": len(documents),
            "reranked_count": len(reranked_docs),
            "relevance_scores": scores,
            "relevant_count": len(relevant_docs),
            "final_chunk_count": len(final_docs)
        })

    return {
        "documents": final_docs
    }




rag_builder = StateGraph(RagState)

rag_builder.add_node("retrieve", retrieve)
rag_builder.add_node("rerank", rerank)

rag_builder.add_edge(START, "retrieve")
rag_builder.add_edge("retrieve", "rerank")
rag_builder.add_edge("rerank", END)

rag_subgraph = rag_builder.compile()