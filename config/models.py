from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
import os
from langchain_cloudflare import CloudflareWorkersAIEmbeddings

load_dotenv()

BGE_embeddings = CloudflareWorkersAIEmbeddings(
    account_id=os.getenv("CLOUDFLARE_ACCOUNT_ID"),
    api_token=os.getenv("CLOUDFLARE_API_TOKEN"),
    model_name="@cf/baai/bge-base-en-v1.5",
    batch_size=20
)

load_dotenv()

class ModelConfig:
    def __init__(self,llm_model="gemini-3.1-flash-lite",temperature=0):
        self.llm = ChatGoogleGenerativeAI(
            model=llm_model,
            temperature=temperature
        )

        self.embeddings = BGE_embeddings


models = ModelConfig()