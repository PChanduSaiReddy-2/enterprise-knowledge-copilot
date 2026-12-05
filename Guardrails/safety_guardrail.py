from pathlib import Path
from nemoguardrails import LLMRails, RailsConfig
from nemoguardrails.rails.llm.options import RailStatus, RailType

from config.models import models
from Guardrails.rails_config.actions import (
    classify_input_safety
)


CONFIG_PATH = (
    Path(__file__).resolve().parent / "rails_config"
)

config = RailsConfig.from_path(str(CONFIG_PATH))

rails = LLMRails(
    config=config,
    llm=models.llm
)

rails.register_action(
    action=classify_input_safety,
    name="classify_input_safety"
)


async def check_safety(query: str) -> dict:
    try:

        result = await rails.check_async(
            messages=[
                {
                    "role": "user",
                    "content": query
                }
            ],
            rail_types=[RailType.INPUT]
        )

        if result.status == RailStatus.BLOCKED:

            return {
                "is_valid": False,
                "message": result.content
            }

        if result.status == RailStatus.PASSED:

            return {
                "is_valid": True,
                "message": None
            }

        return {
            "is_valid": False,
            "message": "Unable to verify input safety."
        }

    except Exception:

        return {
            "is_valid": False,
            "message": (
                "Safety verification is temporarily "
                "unavailable. Please try again."
            )
        }

