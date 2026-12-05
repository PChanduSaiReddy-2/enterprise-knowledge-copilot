from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

configuration = {
    "nlp_engine_name": "spacy",
    "models": [
        {
            "lang_code": "en",
            "model_name": "en_core_web_sm"
        }
    ]
}

provider = NlpEngineProvider(
    nlp_configuration=configuration
)

nlp_engine = provider.create_engine()

analyzer = AnalyzerEngine(
    nlp_engine=nlp_engine,
    supported_languages=["en"]
)

anonymizer = AnonymizerEngine()

HIGH_SENSITIVITY = {
    "IN_AADHAAR",
    "IN_PAN",
    "IN_PASSPORT",
    "IN_BANK_ACCOUNT",
    "CREDIT_CARD",
    "IBAN_CODE",
    "US_BANK_NUMBER",
    "US_SSN",
    "US_PASSPORT",
    "PASSWORD",
    "API_KEY"
}


LOW_SENSITIVITY = {
    "PHONE_NUMBER",
    "EMAIL_ADDRESS",
    "IP_ADDRESS"
}

def check_pii(query: str) -> dict:

    supported_entities = set(
        analyzer.get_supported_entities(language="en")
    )

    entities = list(
        (HIGH_SENSITIVITY | LOW_SENSITIVITY)
        & supported_entities
    )

    results = analyzer.analyze(
        text=query,
        language="en",
        entities=entities,
        score_threshold=0.5
    )


    if not results:
        return {
            "is_valid": True,
            "action": "allow",
            "sanitized_query": query,
            "detected_entities": [],
            "message": None
        }

    detected_entities = list({
        result.entity_type for result in results
    })


    if any(
        result.entity_type in HIGH_SENSITIVITY
        for result in results
    ):
        return {
            "is_valid": False,
            "action": "block",
            "sanitized_query": None,
            "detected_entities": detected_entities,
            "message": (
                "For your privacy and security, please "
                "remove sensitive personal information "
                "and resubmit your question."
            )
        }


    masked_result = anonymizer.anonymize(
        text=query,
        analyzer_results=results,
        operators={
            "DEFAULT": OperatorConfig("replace")
        }
    )

    return {
        "is_valid": True,
        "action": "mask",
        "sanitized_query": masked_result.text,
        "detected_entities": detected_entities,
        "message": (
            "Personal information has been masked "
            "to protect your privacy."
        )
    }

