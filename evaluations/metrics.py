from deepeval.metrics import (
    AnswerRelevancyMetric,
    FaithfulnessMetric,
    GEval
)

from deepeval.test_case import SingleTurnParams

from evaluations.judge import judge



relevancy = AnswerRelevancyMetric(
    threshold=0.8,
    model=judge,
    include_reason=False
)


faithfulness = FaithfulnessMetric(
    threshold=0.8,
    model=judge,
    include_reason=False,
    penalize_ambiguous_claims=True
)


correctness = GEval(
    name="Correctness",
    model=judge,
    threshold=0.8,

    evaluation_steps=[
        "Understand the user's question.",

        "Identify the factual claims in the actual output.",

        "Compare those claims with the expected output.",

        "Penalize incorrect names, numbers, dates, "
        "policies and contradictory information.",

        "Accept different wording that preserves "
        "the same factual meaning.",

        "Do not automatically consider additional information "
        "incorrect simply because it is absent from the reference.",

        "Evaluate factual accuracy independently of completeness.",

        "Give a low score when the answer contains no meaningful "
        "response to an answerable question."
    ],

    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT
    ]
)


completeness = GEval(
    name="Completeness",
    model=judge,
    threshold=0.8,

    evaluation_steps=[
        "Understand all parts of the user's question.",

        "Identify every required piece of information "
        "in the expected output.",

        "Check whether the actual output addresses "
        "each requested part.",

        "Penalize missing information and unanswered "
        "parts of the question.",

        "Accept equivalent wording and concise answers.",

        "Do not reward unnecessary additional information.",

        "Focus on coverage of the requested information. "
        "Factual accuracy is evaluated separately."
    ],

    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.ACTUAL_OUTPUT,
        SingleTurnParams.EXPECTED_OUTPUT
    ]
)


generation_metrics = [
    relevancy,
    correctness,
    completeness,
    faithfulness
]