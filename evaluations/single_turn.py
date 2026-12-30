from dotenv import load_dotenv
from deepeval.evaluate import ErrorConfig
load_dotenv()

import asyncio
from deepeval import evaluate

import asyncio
from unittest.mock import patch

import RAG_system.rag_subGraph as rag_module

from evaluations.run_rag import PacedReranker

from deepeval import evaluate
from deepeval.test_case import LLMTestCase

from deepeval.evaluate import (
    AsyncConfig,
    CacheConfig,
    DisplayConfig
)

from evaluations.dataset import dataset
from evaluations.run_rag import generate_responses

from evaluations.metrics import (
    relevancy,
    correctness,
    completeness,
    faithfulness
)


async def prepare_test_cases():

    with patch.object(
        rag_module,
        "reranker",
        PacedReranker(rag_module.reranker)
    ):
        responses = await generate_responses(dataset.goldens)

    test_cases = []
    cases_without_context = []

    for response in responses:

        test_case = LLMTestCase(
            input=response["input"],
            actual_output=response["actual_output"],
            expected_output=response["expected_output"],
            retrieval_context=response["retrieval_context"]
        )

        if response["blocked"] or not response["retrieval_context"]:
            cases_without_context.append(test_case)

        else:
            test_cases.append(test_case)

    return test_cases, cases_without_context


def run_evaluation(test_cases, metrics):

    if not test_cases:
        return

    return evaluate(
        test_cases=test_cases,
        metrics=metrics,
    

        cache_config=CacheConfig(
            use_cache=False,
            write_cache=False
        ),
        
        async_config=AsyncConfig(
            run_async=False
            # max_concurrent=1
        ),

        display_config=DisplayConfig(
            print_results=False,
            show_indicator=True,
            inspect_after_run=False
        ),

        error_config=ErrorConfig(
            ignore_errors=True
        )
    )


if __name__ == "__main__":

    test_cases, cases_without_context = asyncio.run(
        prepare_test_cases(),
        loop_factory=asyncio.SelectorEventLoop
    )

    run_evaluation(
        test_cases,
        metrics=[
            relevancy,
            correctness,
            completeness,
            faithfulness
        ]
    )

    run_evaluation(
        cases_without_context,
        metrics=[
            relevancy,
            correctness,
            completeness
        ]
    )