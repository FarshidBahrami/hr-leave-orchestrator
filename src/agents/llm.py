"""
Groq LLM client, wired for LangChain. Single place to configure the model
so every node uses consistent settings (and so LangSmith tracing picks up
the right project automatically via env vars set in config/settings.py).
"""

from langchain_groq import ChatGroq
from src.config.settings import settings


def get_llm(temperature: float = 0.0) -> ChatGroq:
    """
    Returns a configured Groq chat model.
    temperature=0.0 by default — this system does policy reasoning and
    structured extraction, not creative generation, so we want determinism.
    """
    return ChatGroq(
        model=settings.GROQ_MODEL,
        api_key=settings.GROQ_API_KEY,
        temperature=temperature,
    )
