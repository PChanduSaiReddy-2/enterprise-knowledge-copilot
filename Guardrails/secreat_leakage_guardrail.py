import re
from langsmith import traceable, get_current_run_tree

SECRET_PATTERNS = {

    "OPENAI_API_KEY":
        r"\bsk-[A-Za-z0-9_-]{20,}\b",

    "GOOGLE_API_KEY":
        r"\bAIza[0-9A-Za-z_-]{35}\b",

    "GITHUB_TOKEN":
        r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b",

    "AWS_ACCESS_KEY":
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",

    "JWT_TOKEN":
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b",

    "PRIVATE_KEY":
        r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----",

    "PASSWORD":
        r"""(?i)\bpassword\s*[:=]\s*["']?[^\s"']{4,}""",

    "GENERIC_SECRET":
        r"""(?i)\b(?:api[_ -]?key|access[_ -]?token|client[_ -]?secret)\s*[:=]\s*["']?[A-Za-z0-9_./+=-]{8,}"""
}

@traceable(
    name="Secret Leakage",
    process_inputs=lambda data: {
        "stage": data.get("stage", "original")
    }
)
def check_secret_leakage(response: str,*,stage:str="original"):

    detected_secrets = []

    for secret_type, pattern in SECRET_PATTERNS.items():

        if re.search(pattern, response):
            detected_secrets.append(secret_type)

    is_valid = not bool(detected_secrets)
    run = get_current_run_tree()

    if run:
        run.add_metadata({
            "stage": stage,
            "blocked": not is_valid,
            "secret_types": detected_secrets
        })

    

    return {
        "is_valid": is_valid,
        "detected_secrets": detected_secrets,
        "message": (
            None if is_valid else
            "The response was blocked because it contains potentially sensitive credentials."
        )
    }

