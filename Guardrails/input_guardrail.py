from Guardrails.input_validation import validate_input
from Guardrails.pii_guardrail import check_pii
from Guardrails.safety_guardrail import check_safety

async def check_input(query : str) -> dict:
    
    validation = validate_input(query)
    if not validation["is_valid"]:
        return {
            "is_valid": False,
            "stage":"input_validation",
            "sanitized_query":None,
            "message":validation["message"],
        }

    
    pii = check_pii(query)
    if not pii["is_valid"]:
        return{
            "is_valid": False,
            "stage": "PII_detection",
            "sanitized_query":None,
            "message": pii["message"]
        }
    sanitized_query = pii["sanitized_query"]


    safety = await check_safety(sanitized_query)
    if not safety["is_valid"]:
        return{
            "is_valid": False,
            "stage": "safety_guardrail",
            "sanitized_query":None,
            "message": safety["message"]
        }


    return {
        "is_valid": True,
        "stage": None,
        "sanitized_query": sanitized_query,
        "message": None
    }