from deepeval.metrics import (
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric
)

from evaluations.judge import judge


contextual_precision = ContextualPrecisionMetric(
    threshold=0.65,
    model=judge,
    include_reason=False
)


contextual_recall = ContextualRecallMetric(
    threshold=0.65,
    model=judge,
    include_reason=False
)


contextual_relevancy = ContextualRelevancyMetric(
    threshold=0.70,
    model=judge,
    include_reason=False
)


retrieval_metrics = [
    contextual_precision,
    contextual_recall,
    contextual_relevancy
]