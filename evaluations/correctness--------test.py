from deepeval.metrics import GEval
from deepeval.test_case import SingleTurnParams
# from evaluations.comple import judge

correctness = GEval(
    name="Correctness",
    # model=judge,
    threshold=0.8,

    evaluation_steps=[
        "Understand the user's question.",
        "Identify the factual information in the expected output.",
        "Compare the actual output against the expected output.",
        "Penalize incorrect facts, contradictions, and wrong numerical values.",
        "Accept equivalent meanings and different wording.",
        "Do not penalize formatting differences.",
        "Focus on factual accuracy rather than completeness."
    ],

    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT
    ]
)