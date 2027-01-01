"""Permanently remove only the tracked BluePeak test document and its revisions."""
import asyncio
import hashlib
import re
from test_document import MARKER, NAME, FILENAME, CONTENT


async def main():
    if not MARKER.is_file():
        print("No tracked test document. Nothing deleted.")
        return

    doc_id = MARKER.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"DOC-[0-9a-f]{32}", doc_id):
        raise ValueError("Unexpected test ID. Nothing deleted.")

    from config.database import init_db, close_db, pool
    from config.vector_store import vector_store
    from document_management.document_manager import STORAGE_PATH

    folder = STORAGE_PATH / doc_id
    if folder.is_symlink() or folder.resolve().parent != STORAGE_PATH.resolve():
        raise ValueError("Unsafe storage path. Nothing deleted.")

    await init_db()
    try:
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute("""
                    SELECT d.document_name, d.department, v.file_name, v.document_hash
                    FROM documents d JOIN document_versions v
                      ON v.document_id = d.document_id AND v.version = 1
                    WHERE d.document_id = %s FOR UPDATE OF d
                """, (doc_id,))
                row = await cur.fetchone()
                if row != (NAME, "HR", FILENAME, hashlib.sha256(CONTENT).hexdigest()):
                    raise ValueError("Original test record missing or different. Nothing deleted.")

                await cur.execute(
                    "SELECT version FROM document_versions WHERE document_id = %s",
                    (doc_id,),
                )
                files = [folder / f"v{v}.md" for (v,) in await cur.fetchall()]
                print(f"Found {NAME} ({doc_id}), {len(files)} version(s).")
                if input("Type DELETE to permanently remove this test: ").strip() != "DELETE":
                    print("Cancelled.")
                    return

                # Clean external storage first. A failed cleanup can be retried
                # while the registry rows and marker are still present.
                ids = vector_store.get(where={"document_id": doc_id}, include=[])["ids"]
                if ids:
                    vector_store.delete(ids=ids)
                for file in files:
                    file.unlink(missing_ok=True)

                await cur.execute("""
                    UPDATE documents SET is_active = FALSE, active_version = NULL
                    WHERE document_id = %s
                """, (doc_id,))
                await cur.execute("DELETE FROM document_chunks WHERE document_id = %s", (doc_id,))
                await cur.execute("DELETE FROM document_versions WHERE document_id = %s", (doc_id,))
                await cur.execute("DELETE FROM documents WHERE document_id = %s", (doc_id,))

        MARKER.unlink(missing_ok=True)
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()
        print(f"Deleted {doc_id} and {len(ids)} vector records.")
    finally:
        await close_db()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=asyncio.SelectorEventLoop)
