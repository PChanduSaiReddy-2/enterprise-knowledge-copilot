from Guardrails.output_pii_guardrail import check_output_pii
from Guardrails.secreat_leakage_guardrail import check_secret_leakage


def check_output(response : str):
    pii_result = check_output_pii(response)
    sanitized_response = pii_result["sanitized_response"]

    secreat_result = check_secret_leakage(response)
    if secreat_result["is_valid"]:
        secret_result = check_secret_leakage(
            sanitized_response
        )

    if not secret_result["is_valid"]:
        return {
            "is_valid": False,
            "stage": "secret_leakage",
            "sanitized_response": None,
            "message": secret_result["message"]
        }
    return{
        "is_valid": True,
        "stage": None,
        "sanitized_response": sanitized_response,
        "message": None
    }