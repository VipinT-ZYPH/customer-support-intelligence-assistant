"""Embedding generation service using Sentence Transformers."""

from typing import List, Optional

from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    """Wraps a SentenceTransformer model with lazy initialization."""

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.device = device
        self._model = None

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            logger.info(
                "Loading embedding model '%s' on device '%s'...",
                self.model_name,
                self.device,
            )
            self._model = SentenceTransformer(self.model_name, device=self.device)
            logger.info("Embedding model loaded successfully.")
        return self._model

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized dense vectors for a batch of texts."""
        if not texts:
            return []
        model = self._load_model()
        embeddings = model.encode(
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embeddings.tolist()

    def embed_query(self, query: str) -> List[float]:
        """Generate a normalized dense vector for a single query string."""
        vectors = self.embed_texts([query])
        return vectors[0] if vectors else []
