import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv("./agents/.env")


def get_llm():
    return ChatGroq(
        model=os.environ["GROQ_MODEL"],
        api_key=os.environ["GROQ_API_KEY"],
        temperature=0.1,
        max_retries=2,
        timeout=30,
    )