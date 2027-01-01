from pathlib import Path
from collections.abc import Iterable

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

HEADERS = [("#" * n, f"h{n}") for n in range(1, 7)]


def build_chunks(documents: Iterable[Document], chunk_size=300, chunk_overlap=30):
    """Return enriched documents for both dense and BM25 indexing."""
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Expected 0 <= chunk_overlap < chunk_size")

    markdown = MarkdownHeaderTextSplitter(
        headers_to_split_on=HEADERS, strip_headers=True
    )
    recursive = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap,
        add_start_index=True
    )
    chunks = []
    seen = set()

    for doc in documents:
        source = Path(str(doc.metadata["source"]).replace("\\", "/"))
        doc_id = str(doc.metadata.get("document_id") or source.stem)
        if doc_id in seen:
            raise ValueError(f"Duplicate document ID {doc_id}. Supply unique document_id metadata.")
        seen.add(doc_id)
        number = 0

        for section_no, section in enumerate(markdown.split_text(doc.page_content), 1):
            headings = [section.metadata[key] for _, key in HEADERS if section.metadata.get(key)]
            if not section.metadata.get("h1"):
                headings.insert(0, str(doc.metadata.get("title") or source.stem))
            breadcrumb = " > ".join(headings)

            for part in recursive.split_documents([section]):
                body = part.page_content
                if not body.strip():
                    continue
                number += 1
                metadata = {**doc.metadata, **part.metadata}
                metadata["section_start_index"] = metadata.pop("start_index")
                metadata.update(
                    source=source.name,
                    document_id=doc_id,
                    chunk_id=f"{doc_id}_{number:03d}",
                    section_number=section_no,
                    heading_path=breadcrumb,
                    original_chunk=body,
                )
                chunks.append(Document(
                    page_content=f"{breadcrumb}\n\n{body}",
                    metadata=metadata,
                ))
    return chunks


def load_chunks(folder, **settings):
    """Read raw Markdown, preserving # markers. Skip README files."""
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(root)
    docs = (
        Document(page_content=path.read_text(encoding="utf-8-sig"),
                 metadata={"source": str(path)})
        for path in sorted(root.rglob("*.md"))
        if path.is_file() and path.name.lower() != "readme.md"
    )
    chunks = build_chunks(docs, **settings)
    if not chunks:
        raise ValueError("No indexable Markdown content found.")
    return chunks


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Preview BluePeak chunks without indexing.")
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    results = load_chunks(args.folder)
    for chunk in results[:5]:
        print("\n---", chunk.metadata["chunk_id"], "---")
        print(chunk.page_content)
    print("\nTotal chunks:", len(results))
    print("Maximum body length:", max(len(c.metadata["original_chunk"]) for c in results))
