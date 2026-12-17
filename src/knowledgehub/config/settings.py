"""Central application configuration.

All paths are resolved from the repository root. Secrets are loaded from the
local .env file or environment variables and are never written to source code.
"""
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore", frozen=True,
    )
    app_name: str = "Claims Assessment"
    environment: Literal["local", "development", "test", "production"] = "local"
    debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    data_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data")
    knowledge_base_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "knowledge_base")
    reference_data_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "reference_data")
    evaluation_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "evaluation")
    metadata_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "metadata")
    chroma_persist_directory: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "chroma")
    chroma_collection_name: str = "knowledgehub_claims"
    sqlite_database_path: Path = Field(default_factory=lambda: PROJECT_ROOT / "data" / "knowledgehub.sqlite3")
    request_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    max_retries: int = Field(default=2, ge=0, le=2)
    max_graph_steps: int = Field(default=25, ge=1, le=50)
    default_retrieval_top_k: int = Field(default=5, ge=1, le=20)
    chunk_size: int = Field(default=900, ge=200, le=3000)
    chunk_overlap: int = Field(default=150, ge=0, le=500)
    retrieval_score_threshold: float = 0.15
    retrieval_fusion_weights: tuple[float, float] = (0.55, 0.45)
    enable_query_expansion: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
