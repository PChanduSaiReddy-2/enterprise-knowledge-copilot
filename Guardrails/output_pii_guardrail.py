from presidio_anonymizer.entities import OperatorConfig
from Guardrails.pii_guardrail import analyzer, anonymizer

PII_ENTITIES = [
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "IN_AADHAAR",
    "IN_PAN"
]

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

    return {
        "pii_detected": bool(results),
        "sanitized_response": sanitized_response,
        "detected_entities": list({
            result.entity_type for result in results
        })
    }

