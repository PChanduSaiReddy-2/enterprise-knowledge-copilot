from langchain_google_genai import (
    ChatGoogleGenerativeAI,
    GoogleGenerativeAIEmbeddings
)
from dotenv import load_dotenv

load_dotenv()

class ModelConfig:
    def __init__(self,llm_model="gemini-3.1-flash-lite",embedding_model="gemini-embedding-001",temperature=0):
        self.llm = ChatGoogleGenerativeAI(
            model=llm_model,
            temperature=temperature
        )

        self.embeddings = GoogleGenerativeAIEmbeddings(
            model=embedding_model
        )


models = ModelConfig()