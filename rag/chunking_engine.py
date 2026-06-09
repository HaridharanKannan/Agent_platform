"""Chunking Engine — fixed, recursive, semantic, document-aware, and code chunkers."""

from __future__ import annotations

import hashlib
import re
from typing import List

from loguru import logger


# ── Strategy implementations ─────────────────────────────────────────────────

def fixed_chunk(text: str, chunk_size: int = 512, chunk_overlap: int = 64) -> List[str]:
    chunks, start = [], 0
    while start < len(text):
        end   = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - chunk_overlap
    return chunks


def recursive_chunk(
    text: str,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
    separators: List[str] | None = None,
) -> List[str]:
    if separators is None:
        separators = ["\n\n", "\n", ". ", " ", ""]

    def _split(t: str, seps: List[str]) -> List[str]:
        if not seps or seps[0] == "":
            return fixed_chunk(t, chunk_size, chunk_overlap)
        sep, rest = seps[0], seps[1:]
        parts = t.split(sep)
        chunks, current = [], ""
        for part in parts:
            candidate = (current + sep + part).strip() if current else part.strip()
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                if len(part.strip()) > chunk_size:
                    chunks.extend(_split(part, rest))
                    current = ""
                else:
                    current = part.strip()
        if current:
            chunks.append(current)
        return chunks

    return _split(text, separators)


def semantic_chunk(
    text: str,
    similarity_threshold: float = 0.5,
    min_chunk_size: int = 100,
) -> List[str]:
    try:
        import nltk
        try:
            sentences = nltk.sent_tokenize(text)
        except LookupError:
            nltk.download("punkt",     quiet=True)
            nltk.download("punkt_tab", quiet=True)
            sentences = nltk.sent_tokenize(text)
    except ImportError:
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]

    if not sentences:
        return []

    try:
        import numpy as np
        from sentence_transformers import SentenceTransformer
        from sklearn.metrics.pairwise import cosine_similarity

        model = SentenceTransformer("all-MiniLM-L6-v2")
        embs  = model.encode(sentences, show_progress_bar=False, convert_to_numpy=True)

        chunks: List[str] = []
        current_sents = [sentences[0]]
        current_emb   = embs[0]

        for i in range(1, len(sentences)):
            sim = cosine_similarity([current_emb], [embs[i]])[0][0]
            if sim >= similarity_threshold:
                current_sents.append(sentences[i])
                current_emb = np.mean(np.vstack([current_emb, embs[i]]), axis=0)
            else:
                blob = " ".join(current_sents).strip()
                if len(blob) >= min_chunk_size:
                    chunks.append(blob)
                elif chunks:
                    chunks[-1] += " " + blob
                else:
                    chunks.append(blob)
                current_sents = [sentences[i]]
                current_emb   = embs[i]

        if current_sents:
            blob = " ".join(current_sents).strip()
            if chunks and len(blob) < min_chunk_size:
                chunks[-1] += " " + blob
            else:
                chunks.append(blob)
        return [c for c in chunks if c.strip()]

    except Exception as e:
        logger.warning(f"Semantic chunking fallback (recursive): {e}")
        return recursive_chunk(text)


def markdown_chunk(text: str, chunk_size: int = 512, chunk_overlap: int = 64) -> List[str]:
    headers  = list(re.finditer(r"^#{1,6}\s+.+$", text, re.MULTILINE))
    if not headers:
        return recursive_chunk(text, chunk_size, chunk_overlap, ["\n\n", "\n", ". ", " "])
    sections = []
    for i, m in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        sec = text[m.start():end].strip()
        if sec:
            sections.append(sec)
    chunks: List[str] = []
    for sec in sections:
        if len(sec) <= chunk_size:
            chunks.append(sec)
        else:
            chunks.extend(recursive_chunk(sec, chunk_size, chunk_overlap))
    return chunks


def code_chunk(text: str, chunk_size: int = 1024, chunk_overlap: int = 128) -> List[str]:
    funcs = list(re.finditer(r"^(?:def|class|async def)\s+\w+", text, re.MULTILINE))
    if not funcs:
        return fixed_chunk(text, chunk_size, chunk_overlap)
    chunks: List[str] = []
    for i, m in enumerate(funcs):
        end = funcs[i + 1].start() if i + 1 < len(funcs) else len(text)
        sec = text[m.start():end].strip()
        if not sec:
            continue
        if len(sec) <= chunk_size:
            chunks.append(sec)
        else:
            chunks.extend(fixed_chunk(sec, chunk_size, chunk_overlap))
    return chunks


def html_chunk(text: str, chunk_size: int = 512, chunk_overlap: int = 64) -> List[str]:
    from html.parser import HTMLParser

    class _Extractor(HTMLParser):
        BLOCKS = {"p","div","h1","h2","h3","h4","h5","h6","li","td","th",
                  "section","article","header","footer","blockquote"}
        def __init__(self):
            super().__init__()
            self.parts: List[str] = []
            self.cur:   List[str] = []
        def handle_starttag(self, tag, attrs):
            if tag.lower() in self.BLOCKS and self.cur:
                self.parts.append(" ".join(self.cur).strip())
                self.cur = []
        def handle_data(self, data):
            d = data.strip()
            if d:
                self.cur.append(d)
        def result(self):
            if self.cur:
                self.parts.append(" ".join(self.cur).strip())
            return "\n\n".join(p for p in self.parts if p)

    try:
        ex = _Extractor()
        ex.feed(text)
        clean = ex.result()
    except Exception:
        clean = re.sub(r"<[^>]+>", " ", text)
        clean = re.sub(r"\s+", " ", clean).strip()
    return recursive_chunk(clean, chunk_size, chunk_overlap)


def json_chunk(text: str, chunk_size: int = 512) -> List[str]:
    import json as _json
    try:
        data = _json.loads(text)
        items = data if isinstance(data, list) else list(data.items()) if isinstance(data, dict) else [data]
        chunks: List[str] = []
        for item in items:
            s = _json.dumps(item, ensure_ascii=False)
            if len(s) <= chunk_size:
                chunks.append(s)
            else:
                chunks.extend(fixed_chunk(s, chunk_size, 0))
        return [c for c in chunks if c.strip()]
    except Exception:
        return recursive_chunk(text, chunk_size, 64)


# ── Engine class ─────────────────────────────────────────────────────────────

class ChunkingEngine:
    """Dispatch to the correct strategy; return chunks + stats."""

    STRATEGIES = {
        "fixed":     "Fixed Size",
        "recursive": "Recursive",
        "semantic":  "Semantic",
        "markdown":  "Markdown",
        "code":      "Code",
        "html":      "HTML",
        "json":      "JSON",
    }

    def chunk(self, text: str, strategy: str, config: dict | None = None) -> List[str]:
        config   = config or {}
        strategy = strategy.lower()
        size     = config.get("chunk_size", 512)
        overlap  = config.get("chunk_overlap", 64)

        if strategy == "fixed":
            return fixed_chunk(text, size, overlap)
        if strategy == "recursive":
            return recursive_chunk(text, size, overlap, config.get("separators"))
        if strategy == "semantic":
            return semantic_chunk(text,
                                  config.get("similarity_threshold", 0.5),
                                  config.get("min_chunk_size", 100))
        if strategy == "markdown":
            return markdown_chunk(text, size, overlap)
        if strategy == "code":
            return code_chunk(text, size, overlap)
        if strategy == "html":
            return html_chunk(text, size, overlap)
        if strategy == "json":
            return json_chunk(text, size)
        logger.warning(f"Unknown strategy '{strategy}', falling back to fixed")
        return fixed_chunk(text, size, overlap)

    def preview(self, text: str, strategy: str, config: dict | None = None) -> dict:
        chunks = self.chunk(text, strategy, config)
        sizes  = [len(c) for c in chunks]
        return {
            "chunks":       chunks[:5],
            "total_chunks": len(chunks),
            "avg_size":     round(sum(sizes) / len(sizes), 1) if sizes else 0,
            "min_size":     min(sizes, default=0),
            "max_size":     max(sizes, default=0),
            "total_chars":  sum(sizes),
            "strategy":     strategy,
        }

    @staticmethod
    def content_hash(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    @staticmethod
    def count_tokens_approx(text: str) -> int:
        """Rough token estimate (~4 chars per token)."""
        return max(1, len(text) // 4)


chunking_engine = ChunkingEngine()
