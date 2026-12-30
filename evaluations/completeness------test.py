import os
import requests

from uuid import uuid4
from dotenv import load_dotenv
from deepeval import evaluate
from deepeval.dataset import Golden, EvaluationDataset
from deepeval.metrics import GEval
from deepeval.models import GeminiModel
from deepeval.test_case import LLMTestCase, SingleTurnParams
from deepeval.evaluate import CacheConfig

load_dotenv()



dataset = EvaluationDataset(
    goldens=[
        Golden(
            input="Who are the CEO and CTO of BluePeak?",
            expected_output="CEO is Ananya Rao and CTO is Vikram Sen."
        ),
        Golden(
            input="What are the different types of leave offered?",
            expected_output=(
                "18 annual paid leaves, 12 sick leaves "
                "and 6 casual leaves."
            )
        ),
        Golden(
            input="Where are the offices and how many employees work there?",
            expected_output=(
                "Bengaluru has 62 employees and Pune has 24 employees."
            )
        ),
        Golden(
            input="What are the notice periods for different employees?",
            expected_output=(
                "Probation employees: 15 calendar days, "
                "confirmed employees: 60 calendar days, "
                "interns: 7 calendar days."
            )
        )
    ]
)



judge = GeminiModel(
    model="gemini-3.1-flash-lite",
    api_key=os.getenv("GEMINI_API_KEY2")
)


completeness = GEval(
    name="Completeness",
    model=judge,
    threshold=0.8,

    evaluation_steps=[
        "Identify all individual requirements in the user's question.",
        "Identify the essential information in the expected output.",
        "Check whether the actual output addresses each requirement.",
        "Penalize missing information and unanswered subquestions.",
        "Accept equivalent wording and different answer structures.",
        "Focus on information coverage. Evaluate factual correctness separately.",
        "Give full marks only when all required information is covered."
    ],

    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT
    ]
)


def get_response(query):

    response = requests.post(
        "http://127.0.0.1:8000/chat",
        json={
            "thread_id": str(uuid4()),
            "query": query
        },
        timeout=120
    )

    response.raise_for_status()

    return response.json()["response"]


test_cases = []

for golden in dataset.goldens:

    actual_output = get_response(golden.input)

    test_case = LLMTestCase(
        input=golden.input,
        actual_output=actual_output,
        expected_output=golden.expected_output
    )

    test_cases.append(test_case)


evaluate(
    test_cases=test_cases,
    metrics=[completeness],
    cache_config=CacheConfig(
        use_cache=False,
        write_cache=False
    )
)
