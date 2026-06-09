"""Sentence-Transformer embedding model (singleton, lazy-loaded).

Resolution order on first use
──────────────────────────────
1. storage/models/<basename>/   — project-local saved copy (offline-capable)
2. HuggingFace Hub download     — only on very first use; saved to (1) afterwards

All subsequent starts load from disk — no internet required.
"""

from __future__ import annotations

import asyncio
import os
import threading
from pathlib import Path
from typing import List

from loguru import logger

from config import settings, BASE_DIR

# ── Process-wide SentenceTransformer cache ────────────────────────────────────
# Shared by EmbeddingModel (singleton) AND EmbeddingRegistry._embed_local so
# each model path is loaded exactly once, regardless of which code path asks
# first.  The double-checked lock prevents duplicate loads under concurrent
# async callers (e.g. two NiceGUI connections starting simultaneously).
_ST_CACHE: dict = {}      # {absolute_path_str: SentenceTransformer}
_ST_LOCK  = threading.Lock()


def _get_or_load_st(load_from: str, device: str = "cpu"):
    """Return a cached SentenceTransformer for *load_from*, loading once."""
    if load_from in _ST_CACHE:
        return _ST_CACHE[load_from]
    with _ST_LOCK:
        if load_from in _ST_CACHE:          # double-checked inside lock
            return _ST_CACHE[load_from]
        from sentence_transformers import SentenceTransformer
        logger.info(f"Loading embedding model from disk: {load_from}")
        _ST_CACHE[load_from] = SentenceTransformer(load_from, device=device)
        logger.info("Embedding model ready.")
        return _ST_CACHE[load_from]


def _local_model_dir(model_name: str) -> Path:
    """Return <project>/storage/models/<basename>, e.g. storage/models/all-MiniLM-L6-v2."""
    basename = model_name.split("/")[-1]
    root = Path(BASE_DIR) / (settings.embeddings.local_models_dir or "storage/models")
    root.mkdir(parents=True, exist_ok=True)
    return root / basename


class EmbeddingModel:
    def __init__(self):
        self._model = None
        self._model_name = settings.embeddings.model
        self._device = settings.embeddings.device

    def _load(self):
        if self._model is not None:
            return

        local_dir = _local_model_dir(self._model_name)

        if local_dir.exists():
            # Block network — we have everything locally
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
            os.environ["HF_HUB_OFFLINE"] = "1"
            self._model = _get_or_load_st(str(local_dir), self._device)
        else:
            from sentence_transformers import SentenceTransformer
            logger.info(
                f"Downloading embedding model '{self._model_name}' from HuggingFace "
                f"and saving to {local_dir} …"
            )
            # Allow network for the one-time download
            os.environ.pop("TRANSFORMERS_OFFLINE", None)
            os.environ.pop("HF_HUB_OFFLINE", None)
            m = SentenceTransformer(self._model_name, device=self._device)
            local_dir.mkdir(parents=True, exist_ok=True)
            m.save(str(local_dir))
            logger.info(f"Embedding model saved to {local_dir}")
            # Store in shared cache so the registry won't reload it
            _ST_CACHE[str(local_dir)] = m
            self._model = m

    def embed(self, texts: List[str]) -> List[List[float]]:
        self._load()
        if not texts:
            return []
        vectors = self._model.encode(texts, show_progress_bar=False, convert_to_numpy=True)
        return vectors.tolist()

    def embed_one(self, text: str) -> List[float]:
        result = self.embed([text])
        return result[0] if result else []

    async def embed_async(self, texts: List[str]) -> List[List[float]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.embed, texts)

    async def embed_one_async(self, text: str) -> List[float]:
        result = await self.embed_async([text])
        return result[0] if result else []

    @property
    def dimension(self) -> int:
        self._load()
        return self._model.get_sentence_embedding_dimension()


embedding_model = EmbeddingModel()
