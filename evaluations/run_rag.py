from uuid import uuid4

from Guardrails.input_guardrail import check_input
from workflow import graph_builder

from config.database import init_db, close_db
from memory.chat_history import create_chat_history_table
import asyncio
from time import monotonic

class PacedReranker:

    def __init__(self, original):
        self.original = original
        self.lock = asyncio.Lock()
        self.next_start = 0.0

    async def acompress_documents(self, *args, **kwargs):

        async with self.lock:

            for attempt in range(2):

                await asyncio.sleep(
                    max(0, self.next_start - monotonic())
                )

                self.next_start = monotonic() + 7

                try:
                    return await self.original.acompress_documents(
                        *args,
                        **kwargs
                    )

                except Exception as exc:

                    if getattr(exc, "status_code", None) != 429:
                        raise

                    self.next_start = monotonic() + 60

                    if attempt == 1:
                        raise

                    print(
                        "Cohere rate limit reached. "
                        "Waiting 60 seconds before retrying."
                    )


async def run_rag(query: str):

    thread_id = str(uuid4())

    guardrail_result = await check_input(query)

    if not guardrail_result["is_valid"]:
        return {
            "actual_output": guardrail_result["message"],
            "retrieval_context": [],
            "blocked": True
        }

    initial_state = {
        "thread_id": thread_id,
        "user_query": guardrail_result["sanitized_query"],
        "retry_count": 0
    }

    result = await graph_builder.ainvoke(
        initial_state,
        config={
            "metadata": {
                "thread_id": thread_id,
                "environment": "evaluation"
            }
        }
    )

    documents = result.get("final_documents", [])

    retrieval_context = [
        f"Source: {doc.metadata.get('source', 'Unknown')}\n"
        f"Document ID: {doc.metadata.get('document_id', 'Unknown')}\n"
        f"Chunk ID: {doc.metadata.get('chunk_id', 'Unknown')}\n"
        f"Content: {doc.page_content}"
        for doc in documents
    ]

    return {
        "actual_output": result["final_response"],
        "retrieval_context": retrieval_context,
        "blocked": result.get("output_valid") is False
    }


async def generate_responses(goldens):

    responses = []

    await init_db()

    try:
        await create_chat_history_table()

        for index, golden in enumerate(goldens, start=1):

            print(f"\n[{index}/{len(goldens)}] {golden.input}")

            try:
                result = await run_rag(golden.input)

                responses.append({
                    "input": golden.input,
                    "expected_output": golden.expected_output,
                    "actual_output": result["actual_output"],
                    "retrieval_context": result["retrieval_context"],
                    "blocked": result["blocked"]
                })

                print("Response generated successfully")

            except Exception as e:
                print(f"RAG execution failed: {e}")

    finally:
        await close_db()

    return responses