"""Embedding Registry — register, test, benchmark, and serve multiple embedding models."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
<<<<<<< HEAD
from collections import OrderedDict
=======
>>>>>>> origin/main
from typing import List, Optional

from loguru import logger

from database.init_db import get_connection


<<<<<<< HEAD
class _EmbedCache:
    """Simple in-process LRU cache for embedding vectors.

    Keyed on (texts_tuple, model_name, task). Saves ~6s per repeated Ollama
    query embedding. Max 256 entries; each entry is a list of float vectors.
    """

    def __init__(self, maxsize: int = 256):
        self._cache: OrderedDict = OrderedDict()
        self._maxsize = maxsize

    def _key(self, texts: list, model_name: str, task: str) -> tuple:
        return (tuple(texts), model_name, task)

    def get(self, texts: list, model_name: str, task: str):
        k = self._key(texts, model_name, task)
        if k in self._cache:
            self._cache.move_to_end(k)
            return self._cache[k]
        return None

    def put(self, texts: list, model_name: str, task: str, vectors: list):
        k = self._key(texts, model_name, task)
        if k in self._cache:
            self._cache.move_to_end(k)
        else:
            if len(self._cache) >= self._maxsize:
                self._cache.popitem(last=False)
        self._cache[k] = vectors


_embed_cache = _EmbedCache(maxsize=256)


=======
>>>>>>> origin/main
# Pre-defined local model catalogue
LOCAL_CATALOGUE = {
    "BAAI/bge-small-en-v1.5":   {"dimensions": 384,  "max_tokens": 512},
    "BAAI/bge-base-en-v1.5":    {"dimensions": 768,  "max_tokens": 512},
    "BAAI/bge-large-en-v1.5":   {"dimensions": 1024, "max_tokens": 512},
    "multilingual-e5-small":    {"dimensions": 384,  "max_tokens": 512},
    "multilingual-e5-base":     {"dimensions": 768,  "max_tokens": 512},
    "multilingual-e5-large":    {"dimensions": 1024, "max_tokens": 512},
    "all-MiniLM-L6-v2":         {"dimensions": 384,  "max_tokens": 256},
    "all-mpnet-base-v2":        {"dimensions": 768,  "max_tokens": 384},
    "nomic-embed-text":         {"dimensions": 768,  "max_tokens": 8192},
    "intfloat/e5-small-v2":     {"dimensions": 384,  "max_tokens": 512},
    "intfloat/e5-base-v2":      {"dimensions": 768,  "max_tokens": 512},
}

REMOTE_PROVIDERS = ["openai", "azure_openai", "cohere", "voyageai", "jina", "custom"]

# _model_cache kept for backwards-compat but no longer used for local models;
# rag.embedding._ST_CACHE is the shared store now.
_model_cache: dict = {}


class EmbeddingRegistry:

    # ── CRUD ─────────────────────────────────────────────────────────────

    async def register(
        self,
        name: str,
        provider: str,
        model_name: str,
        dimensions: int = 384,
        max_tokens: int = 512,
        config: dict | None = None,
    ) -> dict:
        model_id = str(uuid.uuid4())
        config   = config or {}
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO rag_embedding_models
                   (model_id, name, provider, model_name, dimensions, max_tokens, config)
                   VALUES (?,?,?,?,?,?,?)""",
                (model_id, name, provider, model_name, dimensions, max_tokens,
                 json.dumps(config)),
            )
            await db.commit()
        result = await self.get_by_id(model_id)
        return result

    async def get_by_id(self, model_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_embedding_models WHERE model_id = ?", (model_id,)
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def list_models(self) -> List[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM rag_embedding_models ORDER BY provider, name"
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def set_enabled(self, model_id: str, enabled: bool) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE rag_embedding_models SET is_enabled = ? WHERE model_id = ?",
                (1 if enabled else 0, model_id),
            )
            await db.commit()

    async def delete(self, model_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM rag_embedding_models WHERE model_id = ?", (model_id,)
            )
            await db.commit()

    async def save_benchmark(self, model_id: str, data: dict) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE rag_embedding_models SET benchmark_data = ? WHERE model_id = ?",
                (json.dumps(data), model_id),
            )
            await db.commit()

    # ── Seeding ──────────────────────────────────────────────────────────

    async def seed_defaults(self) -> None:
        """Add well-known local models if registry is empty."""
        existing = await self.list_models()
        if existing:
            return
        for model_name, meta in LOCAL_CATALOGUE.items():
            await self.register(
                name=model_name.split("/")[-1],
                provider="local",
                model_name=model_name,
                dimensions=meta["dimensions"],
                max_tokens=meta["max_tokens"],
            )
        logger.info("Seeded default embedding models")

    # ── Task-prefix table ────────────────────────────────────────────────
    # Several embedding models are trained with asymmetric task prefixes.
    # Passing the wrong (or no) prefix produces embeddings in a generic
    # non-retrieval space, making cosine distances nearly meaningless.
    #
    # Format: model-name substring (lower) → {task: prefix_string}
    # "document" = text being indexed; "query" = search query at retrieval time.
    _TASK_PREFIXES: dict[str, dict[str, str]] = {
        "nomic-embed-text": {
            "document": "search_document: ",
            "query":    "search_query: ",
        },
        "mxbai-embed-large": {
            "query": "Represent this sentence for searching relevant passages: ",
        },
        "multilingual-e5": {
            "document": "passage: ",
            "query":    "query: ",
        },
        "intfloat/e5": {
            "document": "passage: ",
            "query":    "query: ",
        },
        "e5-small": {
            "document": "passage: ",
            "query":    "query: ",
        },
        "e5-base": {
            "document": "passage: ",
            "query":    "query: ",
        },
        "e5-large": {
            "document": "passage: ",
            "query":    "query: ",
        },
    }

    @classmethod
    def _task_prefix(cls, model_name: str, task: str) -> str:
        """Return the task prefix string for a model+task pair, or ''."""
        ml = model_name.lower()
        for pattern, prefixes in cls._TASK_PREFIXES.items():
            if pattern in ml:
                return prefixes.get(task, "")
        return ""

    # ── Embedding ────────────────────────────────────────────────────────

    async def embed(
        self,
        texts: List[str],
        model_name: str,
        provider: str = "local",
        config: dict | None = None,
        task: str = "document",
    ) -> List[List[float]]:
        """Embed *texts* using *model_name*.

        Args:
            task: ``"document"`` (default) when embedding content for indexing;
                  ``"query"`` when embedding a search query.  Controls which
                  task-specific prefix is prepended for models that require it
                  (e.g. ``nomic-embed-text``, ``mxbai-embed-large``, ``e5-*``).
        """
        config = config or {}

<<<<<<< HEAD
        # Cache hit check (before prefix expansion so key is on raw text).
        # Query embeddings are deterministic — no need to re-call Ollama/local
        # model for the same text+model combination within this process lifetime.
        cached = _embed_cache.get(texts, model_name, task)
        if cached is not None:
            return cached

=======
>>>>>>> origin/main
        # Apply model-specific task prefix before sending to the provider.
        prefix = self._task_prefix(model_name, task)
        if prefix:
            texts = [prefix + t for t in texts]
            logger.info(
                f"embed: '{model_name}' task={task} → prefix='{prefix.strip()}' "
                f"({len(texts)} texts)"
            )

        # ── Auto-correct provider when pipeline was saved with wrong value ────
        # If provider is 'local' but the model name contains ':' (Ollama tag
        # format like nomic-embed-text:latest) or the model is registered as
        # ollama, redirect to the Ollama provider automatically.
        if provider == "local":
            registered = await self._find_registered(model_name)
            if registered and registered.get("provider") == "ollama":
                provider = "ollama"
                config   = config or {}
                if not config.get("base_url") and registered.get("config"):
                    import json as _j
                    try:
                        cfg = _j.loads(registered["config"] or "{}")
                        if cfg.get("base_url"):
                            config = {**config, "base_url": cfg["base_url"]}
                    except Exception:
                        pass
                logger.info(
                    f"embed: auto-corrected provider local→ollama for '{model_name}'"
                )
            elif ":" in model_name and not model_name.startswith("BAAI/"):
                # Heuristic: model_name contains ':' but is not a HuggingFace path
                # → treat as Ollama model tag
                provider = "ollama"
                logger.info(
                    f"embed: detected Ollama model tag in '{model_name}', using ollama provider"
                )

<<<<<<< HEAD
        # raw_texts holds original text (before prefix) for cache key consistency
        raw_texts = [t[len(prefix):] if prefix and t.startswith(prefix) else t for t in texts]

        if provider == "local":
            vectors = await self._embed_local(texts, model_name, config)
        elif provider == "openai":
            vectors = await self._embed_openai(texts, model_name, config)
        elif provider == "cohere":
            vectors = await self._embed_cohere(texts, model_name, config)
        elif provider == "ollama":
            vectors = await self._embed_ollama(texts, model_name, config)
        else:
            raise ValueError(f"Provider '{provider}' not supported")

        _embed_cache.put(raw_texts, model_name, task, vectors)
        return vectors
=======
        if provider == "local":
            return await self._embed_local(texts, model_name, config)
        if provider == "openai":
            return await self._embed_openai(texts, model_name, config)
        if provider == "cohere":
            return await self._embed_cohere(texts, model_name, config)
        if provider == "ollama":
            return await self._embed_ollama(texts, model_name, config)
        raise ValueError(f"Provider '{provider}' not supported")
>>>>>>> origin/main

    async def _find_registered(self, model_name: str) -> dict | None:
        """Look up a model in the registry by model_name or name (case-insensitive)."""
        try:
            models = await self.list_models()
            for m in models:
                if (m.get("model_name", "").lower() == model_name.lower() or
                        m.get("name", "").lower() == model_name.lower()):
                    return m
        except Exception:
            pass
        return None

    def _project_model_dir(self, model_name: str) -> "Path":
        """
        Return   <project>/storage/models/<model-basename>/
        e.g.     storage/models/all-MiniLM-L6-v2/
                 storage/models/bge-small-en-v1.5/
        The directory is created lazily (only when a model is first saved).
        """
        from pathlib import Path
        from config import BASE_DIR, settings
        basename    = model_name.split("/")[-1]
        models_root = Path(BASE_DIR) / (settings.embeddings.local_models_dir or "storage/models")
        return models_root / basename

    async def _embed_local(
        self, texts: List[str], model_name: str, config: dict | None = None
    ) -> List[List[float]]:
        """
        Load a SentenceTransformer model and embed texts.

        Resolution order
        ─────────────────
        1. config["model_path"]  — explicit folder the user typed in the UI
        2. storage/models/<basename>/  — project-local folder (auto-populated
           on first use by downloading from HuggingFace and saving there)
        3. HuggingFace Hub name  — fallback; only reached if the project models
           folder is somehow unavailable

        After the first download every subsequent call loads from disk.
        """
        import os
        from pathlib import Path
        from config import settings

        config = config or {}

        # ── resolve where to load from ────────────────────────────────────
        explicit = (config.get("model_path") or "").strip()
        if explicit:
            load_from = explicit
            if not Path(explicit).exists():
                raise FileNotFoundError(
                    f"Local model path does not exist: {explicit}\n"
                    f"Copy the model folder there and retry."
                )
            already_local = True
        else:
            project_dir   = self._project_model_dir(model_name)
            load_from     = str(project_dir)
            already_local = project_dir.exists()

        # ── block network when loading purely offline ─────────────────────
        if settings.embeddings.offline_mode or already_local:
            os.environ["TRANSFORMERS_OFFLINE"] = "1"
            os.environ["HF_HUB_OFFLINE"]       = "1"

        device = settings.embeddings.device or "cpu"
        loop   = asyncio.get_event_loop()

        def _run():
            from rag.embedding import _get_or_load_st
            if already_local:
                model = _get_or_load_st(load_from, device)
            else:
                # First use — download from HuggingFace then save into project
                from sentence_transformers import SentenceTransformer
                from rag.embedding import _ST_CACHE
                logger.info(
                    f"Downloading embedding model '{model_name}' from HuggingFace "
                    f"and saving to {load_from} …"
                )
                os.environ.pop("TRANSFORMERS_OFFLINE", None)
                os.environ.pop("HF_HUB_OFFLINE", None)
                m = SentenceTransformer(model_name, device=device)
                from pathlib import Path as _P
                _P(load_from).mkdir(parents=True, exist_ok=True)
                m.save(load_from)
                logger.info(f"Saved embedding model to {load_from}")
                _ST_CACHE[load_from] = m
                model = m

            return model.encode(texts, show_progress_bar=False, convert_to_numpy=True).tolist()

        return await loop.run_in_executor(None, _run)

    async def _embed_ollama(
        self, texts: List[str], model_name: str, config: dict | None = None
    ) -> List[List[float]]:
        """Embed texts via Ollama.

        Supports both API versions automatically:
          >= 0.3: POST /api/embed   with {"input": [list]}   — batched
          < 0.3:  POST /api/embeddings with {"prompt": str}  — one per request

        Texts are truncated to 3000 characters before sending to stay within
        Ollama's default context window (avoids 500 errors on long chunks).

        Pull the model once with: ollama pull <model_name>
        Recommended embedding models:
          nomic-embed-text   — 768 dim, 274 MB, good quality
          mxbai-embed-large  — 1024 dim, 669 MB, high quality
          bge-large          — 1024 dim, 1.2 GB (equivalent to bge-large-en-v1.5)

        Config keys (all optional):
          base_url   — Ollama server URL (default http://localhost:11434)
          max_chars  — max characters per text before truncating (default 3000)
        """
        import httpx

        config   = config or {}
        base_url = (config.get("base_url") or "http://localhost:11434").rstrip("/")
        max_chars = int(config.get("max_chars") or 3000)

        # Truncate long texts to avoid Ollama context-window 500 errors
        safe_texts = [t[:max_chars] if len(t) > max_chars else t for t in texts]

        try:
<<<<<<< HEAD
            # ── Ollama >= 0.3: batched /api/embed ────────────────────────────
            # Use a separate client so a failure here doesn't taint the pool
            # used by the per-text fallback below.
            try:
                async with httpx.AsyncClient(timeout=120.0) as client:
=======
            async with httpx.AsyncClient(timeout=120.0) as client:
                # ── Ollama >= 0.3: batched /api/embed ────────────────────────
                try:
>>>>>>> origin/main
                    resp = await client.post(
                        f"{base_url}/api/embed",
                        json={"model": model_name, "input": safe_texts},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        if "embeddings" in data:
                            return data["embeddings"]
<<<<<<< HEAD
            except httpx.ConnectError:
                raise  # propagate so outer except can wrap it
            except Exception:
                pass  # API not available or wrong version — fall through

            # ── Ollama < 0.3: legacy /api/embeddings one at a time ───────────
            # Each call gets its own client to avoid reusing a tainted connection.
            embeddings = []
            for text in safe_texts:
                vec = await self._ollama_embed_one(
                    base_url, model_name, text
                )
                embeddings.append(vec)
            return embeddings
=======
                except Exception:
                    pass

                # ── Ollama < 0.3: legacy /api/embeddings one at a time ───────
                embeddings = []
                for text in safe_texts:
                    vec = await self._ollama_embed_one(
                        client, base_url, model_name, text
                    )
                    embeddings.append(vec)
                return embeddings
>>>>>>> origin/main

        except httpx.ConnectError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {base_url}. "
                "Start Ollama: ollama serve"
            )

    @staticmethod
    async def _ollama_embed_one(
<<<<<<< HEAD
        base_url: str, model_name: str, text: str
=======
        client, base_url: str, model_name: str, text: str
>>>>>>> origin/main
    ) -> list[float]:
        """Embed a single text with progressive fallback on 500 errors.

        Some texts cause Ollama 500s due to special characters or unusual
        token patterns.  On failure, progressively strips and shortens the
        text until it succeeds or falls back to a zero vector.
<<<<<<< HEAD
        Each attempt uses a fresh httpx client to avoid reusing tainted connections.
=======
>>>>>>> origin/main
        """
        import re as _re

        async def _try(t: str) -> list[float] | None:
<<<<<<< HEAD
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{base_url}/api/embeddings",
                    json={"model": model_name, "prompt": t},
                )
=======
            resp = await client.post(
                f"{base_url}/api/embeddings",
                json={"model": model_name, "prompt": t},
            )
>>>>>>> origin/main
            if resp.status_code == 200:
                data = resp.json()
                if "embedding" in data:
                    return data["embedding"]
                raise ValueError(
                    f"Unexpected Ollama response: {list(data.keys())}. "
                    f"Ensure '{model_name}' is an embedding model."
                )
            return None  # signal retry

        # Attempt 1: full text
        result = await _try(text)
        if result is not None:
            return result

        # Attempt 2: strip non-ASCII / control chars, limit to 2000 chars
        cleaned = _re.sub(r"[^\x20-\x7E\n]", " ", text)
        cleaned = _re.sub(r"\s+", " ", cleaned).strip()
        result  = await _try(cleaned[:2000])
        if result is not None:
            return result

        # Attempt 3: keep only up to the first "|" separator boundary
        # (function name + module path + description, no parameter text)
        # Embedding text format: "FnName | ansa.mod.FnName | description | params…"
        parts   = cleaned.split(" | ")
        summary = " | ".join(parts[:3]).strip()[:1000] or cleaned[:1000]
        result  = await _try(summary)
        if result is not None:
            return result

        # Attempt 4: first 400 chars
        result = await _try(cleaned[:400])
        if result is not None:
            logger.warning(f"Ollama: used short fallback for '{text[:40]}…'")
            return result

        # Final: zero vector
        logger.error(f"Ollama: all attempts failed for '{text[:40]}…', using zero vector")
        try:
            probe = await _try("test")
            dim   = len(probe) if probe else 1024
        except Exception:
            dim = 1024
        return [0.0] * dim

    async def _embed_openai(
        self, texts: List[str], model_name: str, config: dict
    ) -> List[List[float]]:
        import httpx
        api_key = config.get("api_key", "")
        if not api_key:
            raise ValueError("OpenAI API key not configured")
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.openai.com/v1/embeddings",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"input": texts, "model": model_name},
            )
            resp.raise_for_status()
            data = resp.json()["data"]
            return [item["embedding"] for item in sorted(data, key=lambda x: x["index"])]

    async def _embed_cohere(
        self, texts: List[str], model_name: str, config: dict
    ) -> List[List[float]]:
        import httpx
        api_key = config.get("api_key", "")
        if not api_key:
            raise ValueError("Cohere API key not configured")
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://api.cohere.ai/v1/embed",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"texts": texts, "model": model_name, "input_type": "search_document"},
            )
            resp.raise_for_status()
            return resp.json()["embeddings"]

    # ── Test / Benchmark ─────────────────────────────────────────────────

    async def test_model(
        self, model_id: str, test_text: str = "This is a test sentence for embedding."
    ) -> dict:
        info = await self.get_by_id(model_id)
        if not info:
            return {"success": False, "error": "Model not found"}
        try:
            start = time.perf_counter()
            cfg   = json.loads(info.get("config", "{}") or "{}")
            vecs  = await self.embed([test_text], info["model_name"], info["provider"], cfg)
            ms    = int((time.perf_counter() - start) * 1000)
            dims  = len(vecs[0]) if vecs else info["dimensions"]
            return {
                "success":       True,
                "model":         info["model_name"],
                "provider":      info["provider"],
                "dimensions":    dims,
                "latency_ms":    ms,
                "sample_values": (vecs[0][:5] if vecs else []),
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    async def benchmark_models(
        self,
        model_ids: List[str],
        texts: List[str] | None = None,
    ) -> List[dict]:
        texts = texts or [
            "Machine learning is a subset of artificial intelligence.",
            "The quick brown fox jumps over the lazy dog.",
            "Transformer architectures have revolutionized natural language processing.",
            "Vector databases enable fast semantic search at scale.",
            "Retrieval-augmented generation combines retrieval with generative models.",
        ]
        results = []
        for mid in model_ids:
            info = await self.get_by_id(mid)
            if not info:
                continue
            cfg = json.loads(info.get("config", "{}") or "{}")
            try:
                start = time.perf_counter()
                vecs  = await self.embed(texts, info["model_name"], info["provider"], cfg)
                ms    = int((time.perf_counter() - start) * 1000)
                dims  = len(vecs[0]) if vecs else info["dimensions"]
                storage_bytes = dims * 4 * len(texts)  # float32
                results.append({
                    "model_id":     mid,
                    "name":         info["name"],
                    "provider":     info["provider"],
                    "dimensions":   dims,
                    "latency_ms":   ms,
                    "throughput":   round(len(texts) / (ms / 1000), 2) if ms else 0,
                    "storage_kb":   round(storage_bytes / 1024, 1),
                    "success":      True,
                })
                await self.save_benchmark(mid, results[-1])
            except Exception as exc:
                results.append({
                    "model_id": mid,
                    "name":     info["name"],
                    "success":  False,
                    "error":    str(exc),
                })
        return results


embedding_registry = EmbeddingRegistry()
