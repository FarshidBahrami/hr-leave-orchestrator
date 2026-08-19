"""
Supabase client singleton. All tool functions in this module go through
this client using the secret key (server-side, bypasses RLS by design —
this system has no public-facing frontend).
"""

from supabase import create_client, Client
from src.config.settings import settings

_client: Client | None = None


def get_client() -> Client:
    global _client
    if _client is None:
        _client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY)
    return _client
