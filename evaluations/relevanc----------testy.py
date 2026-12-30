import os
import requests

from uuid import uuid4
from dotenv import load_dotenv
from deepeval import evaluate
from deepeval.models import GeminiModel
from deepeval.metrics import AnswerRelevancyMetric
from deepeval.test_case import LLMTestCase
from dataset import goldens

load_dotenv()


judge = GeminiModel(
    model="gemini-3.1-flash-lite",
    api_key=os.getenv("GEMINI_API_KEY2")
)

relevancy = AnswerRelevancyMetric(
    model=judge,
    threshold=0.8,
    include_reason=False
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


def create_test_cases():

    test_cases = []

    for golden in goldens:

        actual_output = get_response(golden.input)

        test_case = LLMTestCase(
            input=golden.input,
            actual_output=actual_output,
            expected_output=golden.expected_output
        )

        test_cases.append(test_case)

    return test_cases



test_cases = create_test_cases()

evaluate(
    test_cases=test_cases,
    metrics=[relevancy]
)