"""
Centralized configuration. Loads from .env and exposes typed settings.
Import `settings` anywhere in the app instead of calling os.environ directly.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # --- Groq ---
    GROQ_API_KEY: str = os.environ["GROQ_API_KEY"]
    GROQ_MODEL: str = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

    # --- Supabase ---
    SUPABASE_URL: str = os.environ["SUPABASE_URL"]
    SUPABASE_SECRET_KEY: str = os.environ["SUPABASE_SECRET_KEY"]

    # --- LangSmith ---
    LANGCHAIN_TRACING_V2: str = os.environ.get("LANGCHAIN_TRACING_V2", "false")
    LANGCHAIN_API_KEY: str = os.environ.get("LANGCHAIN_API_KEY", "")
    LANGCHAIN_PROJECT: str = os.environ.get("LANGCHAIN_PROJECT", "hr-leave-orchestrator")
    # Regional workspaces (e.g. APAC) require a non-default endpoint.
    # Leave blank in .env if your workspace is on the default (US) region.
    LANGCHAIN_ENDPOINT: str = os.environ.get("LANGCHAIN_ENDPOINT", "")

    def __init__(self):
        # Ensure both env var names are set (different LangSmith SDK versions
        # read one or the other) so tracing works regardless of version.
        if self.LANGCHAIN_ENDPOINT:
            os.environ["LANGCHAIN_ENDPOINT"] = self.LANGCHAIN_ENDPOINT
            os.environ["LANGSMITH_ENDPOINT"] = self.LANGCHAIN_ENDPOINT

    # --- Slack ---
    SLACK_BOT_TOKEN: str = os.environ.get("SLACK_BOT_TOKEN", "")
    SLACK_APP_TOKEN: str = os.environ.get("SLACK_APP_TOKEN", "")
    SLACK_SIGNING_SECRET: str = os.environ.get("SLACK_SIGNING_SECRET", "")


settings = Settings()  # __init__ runs here, syncing LANGCHAIN_ENDPOINT / LANGSMITH_ENDPOINT
