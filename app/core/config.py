"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


SUPPORTED_CATEGORIES: List[str] = [
    "manuals",
    "troubleshooting",
    "warranty",
    "faqs",
    "support_policies",
]

# Higher weight = higher authority when resolving overlapping or conflicting policy facts
DEFAULT_CATEGORY_AUTHORITY: dict[str, float] = {
    "warranty": 1.00,
    "support_policies": 0.95,
    "manuals": 0.85,
    "troubleshooting": 0.80,
    "faqs": 0.70,
}


class Settings(BaseSettings):
    """Typed runtime settings loaded from `.env` and environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Customer Support Intelligence Assistant"
    app_env: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Storage paths
    data_dir: Path = Path("data")
    chroma_db_dir: Path = Path("chroma_db")
    chroma_collection_name: str = "support_knowledge_base"

    # Chunking
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # Embeddings
    embedding_model_name: str = "all-MiniLM-L6-v2"
    embedding_device: str = "cpu"

    # Retrieval
    retrieval_top_k: int = 5
    retrieval_per_category_k: int = 2
    retrieval_min_score: float = 0.30
    retrieval_hybrid_boost_weight: float = 0.15

    # Multi-Contextual Prompting (MCP)
    mcp_max_context_chunks: int = 5
    mcp_dedup_similarity_threshold: float = 0.88
    mcp_enable_conflict_detection: bool = True

    # LLM
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral:latest"
    ollama_timeout_seconds: float = 120.0
    ollama_keep_alive: str = "10m"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 320
    llm_num_ctx: int = 2048

    # Evaluation
    eval_dataset_path: Path = Path("evaluation/dataset.json")
    eval_results_dir: Path = Path("evaluation/results")

    @property
    def categories(self) -> List[str]:
        return list(SUPPORTED_CATEGORIES)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
