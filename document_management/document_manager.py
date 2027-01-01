import asyncio
import logging
from pathlib import Path
from uuid import uuid4
from langchain_core.documents import Document
from config.database import pool
from config.vector_store import (
    vector_store,
    CHUNK_SIZE,
    CHUNK_OVERLAP,
    EMBEDDING_MODEL,
    BASE_DIR
)
import re
from document_management.document_registry import (
    deactivate_document
)
from config.models import models

from document_management.hash_utils import (
    generate_chunk_hash
)

from document_management.document_registry import (
    get_document,
    get_next_version
)

from document_management.chunk_registry import (
    get_chunk_hash_map,
    get_chunk_ids
)
from RAG_system.heading_chunking import build_chunks
from document_management.hash_utils import (
    generate_document_hash,
    generate_indexing_hash
)
from document_management.document_registry import (
    create_document,
    create_document_version,
    activate_document_version
)
from document_management.chunk_registry import register_chunks

logger = logging.getLogger(__name__)

STORAGE_PATH = BASE_DIR / "document_storage"


def generate_document_id() -> str:
    return f"DOC-{uuid4().hex}"


def prepare_chunks(
    content: bytes,
    file_name: str,
    document_id: str,
    document_name: str,
    department: str,
    version: int
):

    document = Document(
        page_content=content.decode("utf-8-sig"),
        metadata={
            "source": file_name,
            "document_id": document_id,
            "title": document_name,
            "department": department,
            "version": version
        }
    )

    chunks = build_chunks(
        documents=[document],
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    if not chunks:
        raise ValueError(
            "No valid chunks generated from the document."
        )

    for index, chunk in enumerate(chunks, start=1):

        chunk.metadata["chunk_id"] = (
            f"{document_id}_v{version}_{index:03d}"
        )

    return chunks





def save_original_document(
    content: bytes,
    document_id: str,
    version: int
):

    document_folder = STORAGE_PATH / document_id

    document_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = document_folder / f"v{version}.md"

    with file_path.open("xb") as file:
        file.write(content)

    return file_path





async def add_document(
    content: bytes,
    file_name: str,
    document_name: str,
    department: str,
    document_id: str | None= None
):

    if not content.strip():
        raise ValueError("Document cannot be empty.")

    if not file_name.lower().endswith(".md"):
        raise ValueError("Only Markdown files are supported.")

    if not document_name.strip() or not department.strip():
        raise ValueError(
            "Document name and department are required."
        )

    if document_id is None:
        document_id = generate_document_id()
    else:
        if not re.fullmatch(r"[A-Z]+-\d{3}", document_id):
            raise ValueError("Invalid business document ID.")

        existing = await get_document(document_id)

        if existing:
            raise ValueError(
                f"Document {document_id} already exists."
            )

    version = 1

    document_hash = generate_document_hash(content)

    indexing_hash = generate_indexing_hash(
        embedding_model=EMBEDDING_MODEL,
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    chunks = prepare_chunks(
        content=content,
        file_name=file_name,
        document_id=document_id,
        document_name=document_name,
        department=department,
        version=version
    )

    chunk_ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]

    file_path = None

    try:

        file_path = await asyncio.to_thread(
            save_original_document,
            content,
            document_id,
            version
        )

        await asyncio.to_thread(
            vector_store.add_documents,
            documents=chunks,
            ids=chunk_ids
        )

        async with pool.connection() as conn:

            async with conn.transaction():

                await create_document(
                    conn=conn,
                    document_id=document_id,
                    document_name=document_name,
                    department=department
                )

                await create_document_version(
                    conn=conn,
                    document_id=document_id,
                    version=version,
                    file_name=file_name,
                    document_hash=document_hash,
                    indexing_hash=indexing_hash,
                    chunk_count=len(chunks)
                )

                await register_chunks(
                    conn=conn,
                    document_id=document_id,
                    version=version,
                    chunks=chunks
                )

                await activate_document_version(
                    conn=conn,
                    document_id=document_id,
                    version=version
                )

    except Exception:

        if file_path is not None:

            try:
                await asyncio.to_thread(
                    vector_store.delete,
                    ids=chunk_ids
                )

            except Exception:
                logger.exception(
                    "Failed to clean up embeddings"
                )

            try:
                file_path.unlink(missing_ok=True)

            except OSError:
                logger.exception(
                    "Failed to clean up document"
                )

        raise

    return {
        "success": True,
        "message": "Document added successfully.",
        "document_id": document_id,
        "document_name": document_name,
        "department": department,
        "version": version,
        "chunk_count": len(chunks)
    }



async def get_existing_embeddings(chunk_ids: list[str]):

    if not chunk_ids:
        return {}

    result = await asyncio.to_thread(
        vector_store.get,
        ids=chunk_ids,
        include=["embeddings"]
    )

    if result["embeddings"] is None:
        return {}

    return {
        chunk_id: embedding.tolist()
        for chunk_id, embedding in zip(
            result["ids"],
            result["embeddings"]
        )
    }




async def prepare_embeddings(
    chunks: list[Document],
    old_chunk_map: dict
):

    embeddings = [None] * len(chunks)

    new_texts = []
    new_indices = []

    reused_count = 0

    old_embeddings = await get_existing_embeddings(
        list(set(old_chunk_map.values()))
    )

    for index, chunk in enumerate(chunks):

        chunk_hash = generate_chunk_hash(
            chunk.page_content
        )

        old_chunk_id = old_chunk_map.get(chunk_hash)

        if old_chunk_id in old_embeddings:
            embeddings[index] = old_embeddings[old_chunk_id]
            reused_count += 1

        else:
            new_texts.append(chunk.page_content)
            new_indices.append(index)

    if new_texts:
        new_embeddings = await asyncio.to_thread(
            models.embeddings.embed_documents,
            new_texts
        )

        if len(new_embeddings) != len(new_texts):
            raise ValueError(
                "Embedding count does not match chunk count."
            )

        for index, embedding in zip(
            new_indices,
            new_embeddings
        ):
            embeddings[index] = embedding

    return {
        "embeddings": embeddings,
        "reused_count": reused_count,
        "generated_count": len(new_texts)
    }



async def store_precomputed_embeddings(
    chunks: list[Document],
    embeddings: list
):

    if len(chunks) != len(embeddings):
        raise ValueError("Chunk and embedding count mismatch.")

    if any(embedding is None for embedding in embeddings):
        raise ValueError("Missing embedding detected.")

    await asyncio.to_thread(
        vector_store._collection.upsert,

        ids=[
            chunk.metadata["chunk_id"]
            for chunk in chunks
        ],

        documents=[
            chunk.page_content
            for chunk in chunks
        ],

        metadatas=[
            chunk.metadata
            for chunk in chunks
        ],

        embeddings=embeddings
    )



async def update_document(
    document_id: str,
    content: bytes,
    file_name: str
):

    if not content.strip():
        raise ValueError("Document cannot be empty.")

    if not file_name.lower().endswith(".md"):
        raise ValueError("Only Markdown files are supported.")


    existing_document = await get_document(document_id)

    if not existing_document:
        raise ValueError("Document does not exist.")

    if not existing_document["is_active"]:
        raise ValueError("Document is inactive.")

    old_version = existing_document["active_version"]

    document_hash = generate_document_hash(content)

    indexing_hash = generate_indexing_hash(
        embedding_model=EMBEDDING_MODEL,
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )

    content_changed = (
        existing_document["document_hash"] != document_hash
    )

    config_changed = (
        existing_document["indexing_hash"] != indexing_hash
    )

    if not content_changed and not config_changed:

        return {
            "success": True,
            "message": "Document unchanged. Skipping ingestion.",
            "document_id": document_id,
            "version": old_version,
            "embeddings_generated": 0
        }


    async with pool.connection() as conn:

        old_chunk_ids = await get_chunk_ids(
            conn,
            document_id,
            old_version
        )

        if config_changed:
            old_chunk_map = {}

        else:
            old_chunk_map = await get_chunk_hash_map(
                conn,
                document_id,
                old_version
            )


    new_version = old_version + 1

    chunks = prepare_chunks(
        content=content,
        file_name=file_name,
        document_id=document_id,
        document_name=existing_document["document_name"],
        department=existing_document["department"],
        version=new_version
    )


    embedding_result = await prepare_embeddings(
        chunks=chunks,
        old_chunk_map=old_chunk_map
    )

    embeddings = embedding_result["embeddings"]

    new_chunk_ids = [
        chunk.metadata["chunk_id"]
        for chunk in chunks
    ]


    async with pool.connection() as conn:

        async with conn.transaction():

            next_version = await get_next_version(
                conn,
                document_id
            )

            async with conn.cursor() as cursor:

                await cursor.execute("""
                    SELECT active_version, is_active
                    FROM documents
                    WHERE document_id = %s
                """, (document_id,))

                current = await cursor.fetchone()

            if (
                not current
                or not current[1]
                or current[0] != old_version
                or next_version != new_version
            ):
                raise ValueError(
                    "Document changed during processing. Retry."
                )

            file_path = None

            try:

                file_path = await asyncio.to_thread(
                    save_original_document,
                    content,
                    document_id,
                    new_version
                )

                await store_precomputed_embeddings(
                    chunks,
                    embeddings
                )

                await create_document_version(
                    conn=conn,
                    document_id=document_id,
                    version=new_version,
                    file_name=file_name,
                    document_hash=document_hash,
                    indexing_hash=indexing_hash,
                    chunk_count=len(chunks)
                )

                await register_chunks(
                    conn=conn,
                    document_id=document_id,
                    version=new_version,
                    chunks=chunks
                )

                await activate_document_version(
                    conn=conn,
                    document_id=document_id,
                    version=new_version
                )

            except Exception:

                if file_path is not None:

                    try:
                        await asyncio.to_thread(
                            vector_store.delete,
                            ids=new_chunk_ids
                        )

                        file_path.unlink(missing_ok=True)

                    except Exception:
                        logger.exception(
                            "Failed to clean up new version"
                        )

                raise


    cleanup_pending = False

    if old_chunk_ids:

        try:

            await asyncio.to_thread(
                vector_store.delete,
                ids=old_chunk_ids
            )

        except Exception:

            cleanup_pending = True

            logger.exception(
                "Failed to remove previous embeddings"
            )

    return {
        "success": True,
        "message": "Document updated successfully.",
        "document_id": document_id,
        "previous_version": old_version,
        "current_version": new_version,
        "total_chunks": len(chunks),
        "embeddings_reused": embedding_result["reused_count"],
        "embeddings_generated": embedding_result["generated_count"],
        "cleanup_pending": cleanup_pending
    }



async def remove_document_embeddings(document_id: str):

    result = await asyncio.to_thread(
        vector_store.get,
        where={"document_id": document_id},
        include=[]
    )

    chunk_ids = result["ids"]

    if not chunk_ids:
        return 0

    await asyncio.to_thread(
        vector_store.delete,
        ids=chunk_ids
    )

    remaining = await asyncio.to_thread(
        vector_store.get,
        where={"document_id": document_id},
        include=[],
        limit=1
    )

    if remaining["ids"]:
        raise RuntimeError(
            "Some document embeddings were not deleted."
        )

    return len(chunk_ids)



async def delete_document(document_id: str):

    existing_document = await get_document(document_id)

    if not existing_document:
        raise ValueError("Document does not exist.")

    async with pool.connection() as conn:

        async with conn.transaction():

            deactivated = await deactivate_document(
                conn=conn,
                document_id=document_id
            )

    deleted_embeddings = 0
    cleanup_pending = False

    try:

        deleted_embeddings = await remove_document_embeddings(
            document_id
        )

    except Exception:

        cleanup_pending = True

        logger.exception(
            "Failed to remove document embeddings: %s",
            document_id
        )

    return {
        "success": not cleanup_pending,
        "message": (
            "Document deactivated. Embedding cleanup pending."
            if cleanup_pending
            else "Document deleted successfully."
            if deactivated
            else "Document was already inactive."
        ),
        "document_id": document_id,
        "document_name": existing_document["document_name"],
        "last_version": existing_document["active_version"],
        "is_active": False,
        "deleted_embeddings": deleted_embeddings,
        "cleanup_pending": cleanup_pending
    }