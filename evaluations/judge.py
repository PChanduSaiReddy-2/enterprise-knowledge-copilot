import time
from pathlib import Path
from dotenv import dotenv_values
from deepeval.models import OpenAIModel
from openai import APIStatusError

env_path = Path(__file__).resolve().parent.parent / ".env"

config = dotenv_values(env_path)

account_id = config["CLOUDFLARE_ACCOUNT_ID"].strip()
api_token = config["CLOUDFLARE_API_TOKEN"].strip()


class CloudflareJudge(OpenAIModel):

    def generate(self, *args, **kwargs):

        try:
            return super().generate(*args, **kwargs)

        except APIStatusError as exc:

            if exc.status_code != 408:
                raise

            print("Cloudflare timeout. Retrying in 10 seconds...")

            time.sleep(10)

            return super().generate(*args, **kwargs)


judge = CloudflareJudge(
    model="@cf/zai-org/glm-4.7-flash",
    api_key=api_token,
    base_url=f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1",
    temperature=0.1,
    cost_per_input_token=0,
    cost_per_output_token=0
)