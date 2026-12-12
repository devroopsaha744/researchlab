import os

# Integration tests use a separate database; it is created from the models.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://localhost:5432/researchlab_test")
os.environ["ANTHROPIC_API_KEY"] = ""
