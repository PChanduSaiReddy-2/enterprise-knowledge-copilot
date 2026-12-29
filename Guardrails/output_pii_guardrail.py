from presidio_anonymizer.entities import OperatorConfig
from Guardrails.pii_guardrail import analyzer, anonymizer
from langsmith import traceable, get_current_run_tree

PII_ENTITIES = [
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "IN_AADHAAR",
    "IN_PAN"
]

@traceable(
    name="Output PII",
    process_inputs=lambda data: {
        "response_length": len(data["response"])
    },
    process_outputs=lambda data: {
        "pii_detected": data["pii_detected"],
        "detected_entities": data["detected_entities"]
    }
)
def check_output_pii(response: str):

    results = analyzer.analyze(
        text=response,
        language="en",
        entities=PII_ENTITIES,
        score_threshold=0.5
    )

    sanitized_response = anonymizer.anonymize(
        text=response,
        analyzer_results=results,
        operators={
            "DEFAULT": OperatorConfig(
                "replace",
                {"new_value": "[REDACTED]"}
            )
        }
    ).text

    run = get_current_run_tree()
    if run:
        run.add_metadata({
            "pii_detected": bool(results),
            "pii_count": len(results),
            "response_changed": sanitized_response != response
        })

    return {
        "pii_detected": bool(results),
        "sanitized_response": sanitized_response,
        "detected_entities": list({
            result.entity_type for result in results
        })
    }

