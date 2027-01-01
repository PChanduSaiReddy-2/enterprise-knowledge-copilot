import asyncio

from collections import OrderedDict
from uuid import UUID

from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_core.documents import Document

from config.database import pool
from config.vector_store import vector_store

from document_management.chunk_registry import (
    get_authorized_chunk_ids
)


class HybridRetriever:

    def __init__(self):

        self.cache = OrderedDict()

        self.max_cache_size = 32

        self.weights = [0.65, 0.35]

        self.lock = asyncio.Lock()


    async def get_authorized_ids(
        self,
        user_id: UUID
    ):

        async with pool.connection() as conn:

            return await get_authorized_chunk_ids(
                conn,
                user_id
            )


    def build_retriever(self, chunk_ids):

        data = vector_store.get(
            ids=chunk_ids,
            include=["documents", "metadatas"]
        )

        if set(data["ids"]) != set(chunk_ids):

            raise RuntimeError(
                "PostgreSQL and ChromaDB are out of sync."
            )

        chunks = []

        for record_id, text, metadata in zip(
            data["ids"],
            data["documents"],
            data["metadatas"]
        ):

            if (
                not metadata
                or metadata.get("chunk_id") != record_id
            ):

                raise RuntimeError(
                    "Invalid chunk metadata detected."
                )

            chunks.append(
                Document(
                    page_content=text,
                    metadata=metadata
                )
            )

        dense_retriever = vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={
                "k": min(6, len(chunks)),
                "filter": {
                    "chunk_id": {
                        "$in": list(chunk_ids)
                    }
                }
            }
        )


        bm25_retriever = BM25Retriever.from_documents(
            chunks
        )

        bm25_retriever.k = min(4, len(chunks))

        return EnsembleRetriever(
            retrievers=[
                dense_retriever,
                bm25_retriever
            ],
            weights=self.weights,
            id_key="chunk_id"
        )


    async def refresh(
        self,
        user_id: UUID
    ):

        current_ids = await self.get_authorized_ids(
            user_id
        )

        if not current_ids:
            return None

        cache_key = tuple(current_ids)

        async with self.lock:

            if cache_key in self.cache:

                self.cache.move_to_end(cache_key)

                return self.cache[cache_key]


            new_retriever = await asyncio.to_thread(
                self.build_retriever,
                current_ids
            )

            self.cache[cache_key] = new_retriever


            if len(self.cache) > self.max_cache_size:

                self.cache.popitem(last=False)

            print(
                f"Hybrid retriever created: "
                f"{len(current_ids)} authorized chunks"
            )

            return new_retriever


    async def ainvoke(
        self,
        query: str,
        user_id: UUID
    ):

        retriever = await self.refresh(user_id)

        if retriever is None:
            return []

        documents = await retriever.ainvoke(query)

        return documents


hybrid_retriever = HybridRetriever()