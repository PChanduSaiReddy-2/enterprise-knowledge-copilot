import asyncio
import re
from pathlib import Path
from config.database import init_db, close_db
from document_management.database import (
    create_document_tables
)
from document_management.document_manager import (
    add_document
)
from document_management.document_registry import (
    get_document
)

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_PATH = (
    BASE_DIR
    / "Business_documents"
    / "BluePeak _Solutions"
)

DEPARTMENT_MAP = {
    "HR": "HR",
    "FIN": "Finance",
    "COR": "General",
    "OPS": "Operations",
    "SAL": "Sales",
    "SUP": "Support",
    "ENG": "Engineering",
    "SEC": "Security",
    "CS": "Customer Success",
    "IT": "IT",
    "MKT": "Marketing",
    "PROD": "Product"
}


def extract_department(document_id: str):
    prefix = document_id.split("-")[0]
    if prefix not in DEPARTMENT_MAP:
        raise ValueError(
            f"Unknown department prefix: {prefix}"
        )

    return DEPARTMENT_MAP[prefix]


def extract_document_name(
    content: bytes,
    file_path: Path
):

    text = content.decode("utf-8-sig")
    match = re.search(
        r"^#\s+(.+)$",
        text,
        re.MULTILINE
    )
    if match:
        return match.group(1).strip()
    return file_path.stem


async def ingest_documents():

    if not DATA_PATH.is_dir():
        raise FileNotFoundError(DATA_PATH)
    files = sorted(
        file
        for file in DATA_PATH.rglob("*.md")
        if file.is_file()
        and file.name.lower() != "readme.md"
    )

    if not files:
        raise ValueError("No Markdown documents found.")

    print("Total documents found:", len(files))

    added = 0
    skipped = 0
    failed = 0
    total_chunks = 0

    for file_path in files:

        try:

            document_id = file_path.stem
            existing = await get_document(document_id)
            if existing:
                print(f"Skipped: {document_id}")
                skipped += 1
                continue

            content = file_path.read_bytes()
            department = extract_department(
                document_id
            )

            document_name = extract_document_name(
                content,
                file_path
            )

            result = await add_document(
                content=content,
                file_name=file_path.name,
                document_name=document_name,
                department=department,
                document_id=document_id
            )

            added += 1

            total_chunks += result["chunk_count"]

            print(
                f"Added: {document_id} | "
                f"Department: {department} | "
                f"Chunks: {result['chunk_count']}"
            )

        except Exception as e:

            failed += 1

            print(
                f"Failed: {file_path.name} | {e}"
            )

    print("\nIngestion Summary")
    print("----------------------------")
    print("Total documents:", len(files))
    print("Added:", added)
    print("Skipped:", skipped)
    print("Failed:", failed)
    print("New chunks:", total_chunks)

    if failed:
        raise RuntimeError(
            f"{failed} documents failed during ingestion."
        )


async def main():

    await init_db()

    try:

        await create_document_tables()

        await ingest_documents()

    finally:

        await close_db()


if __name__ == "__main__":

    asyncio.run(
        main(),
        loop_factory=asyncio.SelectorEventLoop
    )