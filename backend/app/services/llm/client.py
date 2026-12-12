from functools import lru_cache

import anthropic

from app.config import get_settings


@lru_cache
def get_claude() -> anthropic.AsyncAnthropic | None:
    s = get_settings()
    if not s.anthropic_api_key:
        return None
    return anthropic.AsyncAnthropic(api_key=s.anthropic_api_key, timeout=60.0, max_retries=2)
