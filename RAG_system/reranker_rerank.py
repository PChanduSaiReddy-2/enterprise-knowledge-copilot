from langchain_cohere import CohereRerank
from dotenv import load_dotenv

load_dotenv()

reranker = CohereRerank(
    model="rerank-v3.5",
    top_n=5
)