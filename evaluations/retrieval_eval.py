from dotenv import load_dotenv
from deepeval.evaluate import ErrorConfig

load_dotenv()

import asyncio

from deepeval import evaluate
from deepeval.test_case import LLMTestCase

from deepeval.evaluate import (
    AsyncConfig,
    CacheConfig,
    DisplayConfig
)

from evaluations.dataset import dataset
from evaluations.retrieval_metrics import retrieval_metrics

from RAG_system.rag_subGraph import rag_subgraph


async def prepare_test_cases():

    test_cases = []

    goldens = dataset.goldens[:7]

    for index, golden in enumerate(goldens, start=1):

        result = await rag_subgraph.ainvoke({
            "query": golden.input
        })

        documents = result["documents"]

        retrieval_context = [
            doc.page_content
            for doc in documents
        ]

        if not retrieval_context:
            raise RuntimeError(
                f"No documents retrieved for: {golden.input}"
            )

        test_case = LLMTestCase(
            input=golden.input,
            expected_output=golden.expected_output,
            actual_output="\n\n".join(retrieval_context),
            retrieval_context=retrieval_context
        )

        test_cases.append(test_case)

    return test_cases


def run_evaluation(test_cases):

    return evaluate(
        test_cases=test_cases,

        metrics=retrieval_metrics,

        identifier="BluePeak-Retrieval-Evaluation",

        hyperparameters={
            "dense_weight": 0.65,
            "bm25_weight": 0.35,
            "top_k": 3,
            "reranker": "Cohere"
        },

        async_config=AsyncConfig(
            run_async=True,
            max_concurrent=2,
            throttle_value=1
        ),

        error_config=ErrorConfig(
            ignore_errors=True
        ),

        cache_config=CacheConfig(
            use_cache=False,
            write_cache=False
        ),

        display_config=DisplayConfig(
            print_results=False,
            show_indicator=True,
            inspect_after_run=False
        )
    )


if __name__ == "__main__":

    test_cases = asyncio.run(
        prepare_test_cases()
    )

    run_evaluation(test_cases)