"""Central typed configuration for RepoPilot.

All tunables that affect security, resource limits, or provider selection
are read from the environment so that behavior is reproducible and never
hardcoded deep inside business logic.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = Field(default="development", alias="APP_ENV")

    # Storage
    storage_root: Path = Field(default=Path("./data"), alias="STORAGE_ROOT")
    database_url: str = Field(
        default="sqlite:///./data/repopilot.db", alias="DATABASE_URL"
    )

    # LLM provider
    llm_provider: str = Field(default="fake", alias="LLM_PROVIDER")  # fake | anthropic
    llm_model: str = Field(default="claude-sonnet-4-6", alias="LLM_MODEL")
    llm_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    # Embeddings
    embedding_provider: str = Field(default="fake", alias="EMBEDDING_PROVIDER")

    # Ingestion / indexing limits
    max_repo_bytes: int = Field(default=200_000_000, alias="MAX_REPO_BYTES")
    max_file_bytes: int = Field(default=1_500_000, alias="MAX_FILE_BYTES")
    max_file_count: int = Field(default=20_000, alias="MAX_FILE_COUNT")

    # Patch limits
    max_patch_lines: int = Field(default=800, alias="MAX_PATCH_LINES")
    max_patch_files: int = Field(default=8, alias="MAX_PATCH_FILES")

    # Agent
    max_agent_iterations: int = Field(default=3, alias="MAX_AGENT_ITERATIONS")
    retrieval_top_k: int = Field(default=8, alias="RETRIEVAL_TOP_K")
    context_max_chars: int = Field(default=20_000, alias="CONTEXT_MAX_CHARS")
    context_max_files: int = Field(default=10, alias="CONTEXT_MAX_FILES")

    # Sandbox
    sandbox_backend: str = Field(default="local_unsafe", alias="SANDBOX_BACKEND")
    # local_unsafe | docker | fake
    sandbox_timeout_seconds: int = Field(default=60, alias="SANDBOX_TIMEOUT_SECONDS")
    sandbox_memory_limit: str = Field(default="512m", alias="SANDBOX_MEMORY_LIMIT")
    sandbox_cpu_limit: str = Field(default="1", alias="SANDBOX_CPU_LIMIT")
    sandbox_network_enabled: bool = Field(default=False, alias="SANDBOX_NETWORK_ENABLED")
    sandbox_max_output_bytes: int = Field(default=200_000, alias="SANDBOX_MAX_OUTPUT_BYTES")

    def ensure_storage(self) -> Path:
        self.storage_root.mkdir(parents=True, exist_ok=True)
        return self.storage_root


settings = Settings()
