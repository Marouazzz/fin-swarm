import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv("./agents/.env")


def get_llm():
    """
    Initialize any chat model provider (ollama, groq, openai, etc.) via init_chat_model.

    Priority:
      1. LLM_PROVIDER + LLM_MODEL (generic provider-agnostic config)
      2. Legacy fallback: GROQ_MODEL + GROQ_API_KEY (keeps existing Groq setups working)
    """
    provider = os.getenv("LLM_PROVIDER")
    model = os.getenv("LLM_MODEL")

    if not provider or not model:
        if os.getenv("GROQ_MODEL") and os.getenv("GROQ_API_KEY"):
            provider = "groq"
            model = os.environ["GROQ_MODEL"]
        else:
            raise RuntimeError(
                "LLM not configured. Set LLM_PROVIDER and LLM_MODEL in agents/.env "
                "(or GROQ_MODEL and GROQ_API_KEY for Groq)."
            )

    kwargs = {"temperature": 0.1}

    if provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL")
        if base_url:
            kwargs["base_url"] = base_url
    else:
        api_key = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY")
        if api_key:
            kwargs["api_key"] = api_key
        kwargs["max_retries"] = 2
        kwargs["timeout"] = 30

    return init_chat_model(model=model, model_provider=provider, **kwargs)
