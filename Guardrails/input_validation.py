MAX_INPUT_LENGTH = 4000

def validate_input(query : str) -> dict:
    if not query.strip():
        return{
            "is_valid": False,
            "reason": "empty_input",
            "message": "Please enter a valid question."
        }

    if len(query) > MAX_INPUT_LENGTH:
        return{
            "is_valid": False,
            "reason": "input_too_long",
            "message": "Your input exceeds the maximum allowed length."
        }

    return{
        "is_valid": True,
        "reason": None,
        "message": None
    }