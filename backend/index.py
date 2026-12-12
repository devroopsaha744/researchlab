# Vercel / ASGI entrypoint. Locally use: uv run uvicorn app.main:app --reload
from app.main import app  # noqa: F401
