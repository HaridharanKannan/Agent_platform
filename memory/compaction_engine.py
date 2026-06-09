"""Context Compaction Engine.

Implements four compaction strategies backed by the local Ollama LLM,
full memory versioning with branching support, memory diffing, and
per-message importance scoring.

Strategies
----------
1. abstractive    – Executive summary: key decisions + open tasks
2. hierarchical   – Message → Summary → Meta-summary → Knowledge notes
3. fact_extraction – Entities, relationships, and key facts as JSON
4. task_based     – Preserve requirements/decisions, strip chit-chat
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from database.init_db import get_connection
from memory.context_manager import estimate_tokens


# ── Importance level definitions ──────────────────────────────────────────────
_IMPORTANCE_LEVELS = {
    "critical":   1.0,
    "high":       0.75,
    "medium":     0.5,
    "low":        0.25,
    "disposable": 0.0,
}

_CRITICAL_SIGNALS = [
    "decision", "requirement", "constraint", "deliverable", "must", "must not",
    "deadline", "approved", "rejected", "error", "exception", "critical",
]
_LOW_SIGNALS = [
    "thank you", "thanks", "ok", "okay", "sure", "got it", "yes", "no",
    "hello", "hi", "bye", "goodbye", "please",
]


def _score_importance(content: str, role: str = "user") -> tuple[float, str]:
    """Heuristic importance score for a single message."""
    lower = content.lower()
    word_count = len(content.split())

    # Disposable: very short exchanges
    if word_count <= 3:
        return 0.05, "disposable"

    # Check for critical signals
    critical_hits = sum(1 for s in _CRITICAL_SIGNALS if s in lower)
    if critical_hits >= 2 or (role == "assistant" and word_count > 150):
        return 1.0, "critical"

    # Check for low-value signals
    low_hits = sum(1 for s in _LOW_SIGNALS if s in lower)
    if low_hits >= 2 and word_count < 20:
        return 0.15, "low"

    # Medium / High based on length and role
    if role == "assistant" and word_count > 80:
        score = 0.7
        level = "high"
    elif word_count > 40:
        score = 0.5
        level = "medium"
    else:
        score = 0.35
        level = "low"

    return score, level


def _compress_priority(importance_level: str) -> str:
    return {
        "critical":   "never_compress",
        "high":       "compress_last",
        "medium":     "compress_normal",
        "low":        "compress_first",
        "disposable": "drop_first",
    }.get(importance_level, "compress_normal")


def _retention_policy(importance_level: str) -> str:
    return {
        "critical":   "permanent",
        "high":       "long_term",
        "medium":     "standard",
        "low":        "short_term",
        "disposable": "ephemeral",
    }.get(importance_level, "standard")


def _fmt_messages(messages: list[dict]) -> str:
    """Format a list of chat messages into a plain-text block."""
    lines = []
    for m in messages:
        role = m.get("role", "user").upper()
        content = m.get("content", "").strip()
        if content:
            lines.append(f"[{role}]: {content}")
    return "\n\n".join(lines)


# ── LLM call wrapper ─────────────────────────────────────────────────────────

async def _llm_compact(prompt: str, model: str = "") -> str:
    """Call the local Ollama LLM for compaction.  Returns the response text."""
    try:
        from models.ollama_client import ollama_client
        from config import settings

        use_model = model or settings.ollama.default_model
        messages = [{"role": "user", "content": prompt}]
        response = await ollama_client.chat(messages, model=use_model, temperature=0.2)
        return response.strip() if response else ""
    except Exception as exc:
        logger.warning(f"CompactionEngine LLM call failed: {exc}")
        return ""


# ── Main engine ───────────────────────────────────────────────────────────────

class CompactionEngine:

    # ------------------------------------------------------------------ #
    # Strategy 1: Abstractive summary                                      #
    # ------------------------------------------------------------------ #

    async def compact_abstractive(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
        thread_id: str = "",
        model: str = "",
    ) -> dict:
        """Produce a concise executive summary of the conversation."""
        raw_text = _fmt_messages(messages)
        prompt = (
            "You are a memory compaction assistant.\n"
            "Summarise the following conversation in a structured format.\n\n"
            "Output ONLY these sections:\n"
            "## Executive Summary\n(2-4 sentences)\n\n"
            "## Key Decisions\n- (bullet list)\n\n"
            "## Important Facts\n- (bullet list)\n\n"
            "## Open Tasks\n- (bullet list)\n\n"
            "## Context Preserved\n(what the user would need to continue effectively)\n\n"
            "CONVERSATION:\n" + raw_text
        )
        compact_text = await _llm_compact(prompt, model)
        if not compact_text:
            compact_text = self._fallback_abstractive(messages)

        return await self._create_version(
            session_id=session_id,
            user_id=user_id,
            thread_id=thread_id,
            strategy="abstractive",
            label="Abstractive Summary",
            source_messages=messages,
            compressed_text=compact_text,
        )

    # ------------------------------------------------------------------ #
    # Strategy 2: Hierarchical compression                                 #
    # ------------------------------------------------------------------ #

    async def compact_hierarchical(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
        thread_id: str = "",
        model: str = "",
    ) -> dict:
        """Three-pass compression: message → summary → meta-summary → notes."""
        raw_text = _fmt_messages(messages)

        # Pass 1: chunk-level summaries (~10 messages per chunk)
        chunks = [messages[i:i+10] for i in range(0, len(messages), 10)]
        chunk_summaries = []
        for idx, chunk in enumerate(chunks):
            p = (
                f"Summarise this conversation segment (chunk {idx+1}/{len(chunks)}) "
                f"in 3-5 sentences. Focus on key information only.\n\n"
                + _fmt_messages(chunk)
            )
            s = await _llm_compact(p, model)
            chunk_summaries.append(s or _fmt_messages(chunk[:2]))

        # Pass 2: meta-summary of all chunk summaries
        meta_prompt = (
            "Create a meta-summary from these conversation chunks:\n\n"
            + "\n---\n".join(chunk_summaries)
            + "\n\nOutput:\n"
              "## Meta Summary\n(3-5 sentences)\n\n"
              "## Knowledge Notes\n- (bullet list of reusable facts)\n"
        )
        meta = await _llm_compact(meta_prompt, model)
        compact_text = meta or "\n".join(chunk_summaries)

        return await self._create_version(
            session_id=session_id,
            user_id=user_id,
            thread_id=thread_id,
            strategy="hierarchical",
            label="Hierarchical Compression",
            source_messages=messages,
            compressed_text=compact_text,
        )

    # ------------------------------------------------------------------ #
    # Strategy 3: Fact extraction                                          #
    # ------------------------------------------------------------------ #

    async def compact_fact_extraction(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
        thread_id: str = "",
        model: str = "",
    ) -> dict:
        """Extract structured facts, entities, and relationships."""
        raw_text = _fmt_messages(messages)
        prompt = (
            "Extract structured knowledge from this conversation.\n"
            "Return valid JSON with these keys:\n"
            '{\n'
            '  "facts": ["<fact>"],\n'
            '  "entities": [{"name": "", "type": "", "description": ""}],\n'
            '  "relationships": [{"from": "", "to": "", "relation": ""}],\n'
            '  "decisions": ["<decision>"],\n'
            '  "open_questions": ["<question>"]\n'
            '}\n\n'
            "CONVERSATION:\n" + raw_text
        )
        raw_response = await _llm_compact(prompt, model)
        # Validate JSON or fall back gracefully
        try:
            parsed = json.loads(raw_response)
            compact_text = json.dumps(parsed, indent=2)
        except Exception:
            # Try to extract JSON block if LLM wrapped it in markdown
            m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_response, re.DOTALL)
            if m:
                try:
                    parsed = json.loads(m.group(1))
                    compact_text = json.dumps(parsed, indent=2)
                except Exception:
                    compact_text = raw_response or self._fallback_fact_list(messages)
            else:
                compact_text = raw_response or self._fallback_fact_list(messages)

        return await self._create_version(
            session_id=session_id,
            user_id=user_id,
            thread_id=thread_id,
            strategy="fact_extraction",
            label="Fact Extraction",
            source_messages=messages,
            compressed_text=compact_text,
        )

    # ------------------------------------------------------------------ #
    # Strategy 4: Task-based compression                                   #
    # ------------------------------------------------------------------ #

    async def compact_task_based(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
        thread_id: str = "",
        model: str = "",
    ) -> dict:
        """Keep requirements/decisions/constraints; strip chit-chat."""
        raw_text = _fmt_messages(messages)
        prompt = (
            "Compress this conversation for task continuation.\n"
            "KEEP: requirements, decisions, constraints, deliverables, errors, key code.\n"
            "REMOVE: greetings, thanks, filler phrases, repeated reasoning, chit-chat.\n\n"
            "Output sections:\n"
            "## Requirements\n- (list)\n\n"
            "## Decisions Made\n- (list)\n\n"
            "## Constraints\n- (list)\n\n"
            "## Deliverables\n- (list)\n\n"
            "## Current State\n(brief paragraph of where things stand)\n\n"
            "CONVERSATION:\n" + raw_text
        )
        compact_text = await _llm_compact(prompt, model)
        if not compact_text:
            compact_text = self._fallback_task_extract(messages)

        return await self._create_version(
            session_id=session_id,
            user_id=user_id,
            thread_id=thread_id,
            strategy="task_based",
            label="Task-Based Compression",
            source_messages=messages,
            compressed_text=compact_text,
        )

    # ------------------------------------------------------------------ #
    # Version management                                                   #
    # ------------------------------------------------------------------ #

    async def create_raw_version(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
        thread_id: str = "",
    ) -> dict:
        """Snapshot the current raw conversation as version v0."""
        raw_text = _fmt_messages(messages)
        return await self._create_version(
            session_id=session_id,
            user_id=user_id,
            thread_id=thread_id,
            strategy="raw",
            label="Raw Snapshot",
            source_messages=messages,
            compressed_text=raw_text,
            parent_id="",
        )

    async def list_versions(
        self,
        session_id: str,
        user_id: int,
        thread_id: str = "",
    ) -> list[dict]:
        async with get_connection() as db:
            if thread_id:
                cur = await db.execute(
                    """SELECT version_id, parent_id, strategy, label,
                              token_count_raw, token_count_compact,
                              compression_ratio, message_count, created_at
                       FROM memory_versions
                       WHERE session_id=? AND user_id=? AND thread_id=? AND is_active=1
                       ORDER BY created_at DESC""",
                    (session_id, user_id, thread_id),
                )
            else:
                cur = await db.execute(
                    """SELECT version_id, parent_id, strategy, label,
                              token_count_raw, token_count_compact,
                              compression_ratio, message_count, created_at
                       FROM memory_versions
                       WHERE session_id=? AND user_id=? AND is_active=1
                       ORDER BY created_at DESC""",
                    (session_id, user_id),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def list_all_versions(self, user_id: int, limit: int = 100) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT version_id, parent_id, session_id, thread_id,
                          strategy, label, token_count_raw, token_count_compact,
                          compression_ratio, message_count, created_at
                   FROM memory_versions
                   WHERE user_id=? AND is_active=1
                   ORDER BY created_at DESC LIMIT ?""",
                (user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_version(self, version_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM memory_versions WHERE version_id=?",
                (version_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["source_messages"] = json.loads(d.get("source_messages", "[]"))
        except Exception:
            d["source_messages"] = []
        return d

    async def delete_version(self, version_id: str, user_id: int) -> bool:
        async with get_connection() as db:
            await db.execute(
                "UPDATE memory_versions SET is_active=0 WHERE version_id=? AND user_id=?",
                (version_id, user_id),
            )
            await db.commit()
        await self._audit(user_id=user_id, action="delete_version", version_id=version_id)
        return True

    async def restore_version(
        self,
        version_id: str,
        session_id: str,
        user_id: int,
    ) -> dict:
        """Restore messages from a version back into active chat_history."""
        ver = await self.get_version(version_id)
        if not ver:
            return {"ok": False, "error": "Version not found"}

        messages = ver.get("source_messages", [])
        strategy = ver.get("strategy", "")

        if strategy == "raw" and messages:
            # Re-inject raw messages into chat_history for this session
            async with get_connection() as db:
                for msg in messages:
                    await db.execute(
                        """INSERT OR IGNORE INTO chat_history
                           (thread_id, session_id, user_id, role, content, metadata)
                           VALUES (?,?,?,?,?,?)""",
                        (ver.get("thread_id", ""), session_id, user_id,
                         msg.get("role", "user"), msg.get("content", ""), "{}"),
                    )
                await db.commit()
            await self._audit(
                user_id=user_id, action="restore_raw_version",
                version_id=version_id, session_id=session_id,
            )
            return {"ok": True, "restored_messages": len(messages), "strategy": "raw"}
        else:
            # For compacted versions, return the compressed text for the UI to display
            await self._audit(
                user_id=user_id, action="restore_compact_version",
                version_id=version_id, session_id=session_id,
            )
            return {
                "ok": True,
                "strategy": strategy,
                "compact_text": ver.get("compressed_text", ""),
                "message": "Compacted version loaded — use as context prefix.",
            }

    # ------------------------------------------------------------------ #
    # Diff viewer                                                          #
    # ------------------------------------------------------------------ #

    async def diff_versions(
        self, version_id_a: str, version_id_b: str
    ) -> dict:
        """Compare two versions, returning a structured diff object."""
        va = await self.get_version(version_id_a)
        vb = await self.get_version(version_id_b)
        if not va or not vb:
            return {"error": "One or both versions not found"}

        text_a = va.get("compressed_text", "")
        text_b = vb.get("compressed_text", "")

        lines_a = set(text_a.splitlines())
        lines_b = set(text_b.splitlines())

        preserved  = list(lines_a & lines_b)
        removed    = list(lines_a - lines_b)
        added      = list(lines_b - lines_a)

        return {
            "version_a": {
                "version_id":    va["version_id"],
                "strategy":      va["strategy"],
                "label":         va["label"],
                "token_count":   va["token_count_compact"],
                "created_at":    va["created_at"],
            },
            "version_b": {
                "version_id":    vb["version_id"],
                "strategy":      vb["strategy"],
                "label":         vb["label"],
                "token_count":   vb["token_count_compact"],
                "created_at":    vb["created_at"],
            },
            "text_a":    text_a,
            "text_b":    text_b,
            "preserved": preserved[:50],
            "removed":   removed[:50],
            "added":     added[:50],
            "token_delta": vb["token_count_compact"] - va["token_count_compact"],
            "compression_improvement": round(
                (1 - vb["token_count_compact"] / max(1, va["token_count_compact"])) * 100, 1
            ),
        }

    # ------------------------------------------------------------------ #
    # Importance scoring                                                   #
    # ------------------------------------------------------------------ #

    async def score_messages(
        self,
        messages: list[dict],
        session_id: str,
        user_id: int,
    ) -> list[dict]:
        """Score each message and persist results.  Returns scored list."""
        results = []
        for msg in messages:
            content  = msg.get("content", "")
            role     = msg.get("role", "user")
            score, level = _score_importance(content, role)
            priority = _compress_priority(level)
            retention = _retention_policy(level)
            score_id  = str(uuid.uuid4())
            msg_hash  = self._hash_msg(content)

            try:
                async with get_connection() as db:
                    await db.execute(
                        """INSERT OR IGNORE INTO memory_importance_scores
                           (score_id, session_id, user_id, message_hash, role,
                            content_preview, importance_score, importance_level,
                            compression_priority, retention_policy)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (score_id, session_id, user_id, msg_hash, role,
                         content[:200], score, level, priority, retention),
                    )
                    await db.commit()
            except Exception as exc:
                logger.debug(f"score_messages persist: {exc}")

            results.append({
                **msg,
                "score_id":           score_id,
                "importance_score":   score,
                "importance_level":   level,
                "compression_priority": priority,
                "retention_policy":   retention,
            })
        return results

    async def get_importance_scores(
        self, session_id: str, user_id: int, limit: int = 200
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT * FROM memory_importance_scores
                   WHERE session_id=? AND user_id=?
                   ORDER BY scored_at DESC LIMIT ?""",
                (session_id, user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Cross-memory search                                                  #
    # ------------------------------------------------------------------ #

    async def search_all_memory(
        self,
        query: str,
        user_id: int,
        types: Optional[list[str]] = None,
        limit: int = 50,
    ) -> list[dict]:
        """Search across conversations, facts, episodes, and versions."""
        types = types or ["conversation", "semantic", "episodic", "version"]
        results = []
        q = f"%{query}%"

        async with get_connection() as db:
            if "conversation" in types:
                cur = await db.execute(
                    """SELECT 'conversation' AS memory_type, id AS object_id,
                              role, content AS preview, created_at
                       FROM chat_history
                       WHERE user_id=? AND content LIKE ?
                       ORDER BY created_at DESC LIMIT ?""",
                    (user_id, q, limit),
                )
                results.extend(dict(r) for r in await cur.fetchall())

            if "semantic" in types:
                cur = await db.execute(
                    """SELECT 'semantic' AS memory_type, memory_id AS object_id,
                              memory_type AS role, content AS preview, created_at
                       FROM semantic_memories
                       WHERE user_id=? AND content LIKE ? AND status='active'
                       ORDER BY created_at DESC LIMIT ?""",
                    (user_id, q, limit),
                )
                results.extend(dict(r) for r in await cur.fetchall())

            if "episodic" in types:
                cur = await db.execute(
                    """SELECT 'episodic' AS memory_type, episode_id AS object_id,
                              outcome_quality AS role,
                              (task || ' → ' || outcome) AS preview, created_at
                       FROM episodic_memories
                       WHERE user_id=? AND (task LIKE ? OR outcome LIKE ?)
                       ORDER BY created_at DESC LIMIT ?""",
                    (user_id, q, q, limit),
                )
                results.extend(dict(r) for r in await cur.fetchall())

            if "version" in types:
                cur = await db.execute(
                    """SELECT 'version' AS memory_type, version_id AS object_id,
                              strategy AS role, compressed_text AS preview, created_at
                       FROM memory_versions
                       WHERE user_id=? AND compressed_text LIKE ? AND is_active=1
                       ORDER BY created_at DESC LIMIT ?""",
                    (user_id, q, limit),
                )
                results.extend(dict(r) for r in await cur.fetchall())

        # Sort by recency
        results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return results[:limit]

    # ------------------------------------------------------------------ #
    # Compaction audit                                                     #
    # ------------------------------------------------------------------ #

    async def get_compaction_audit(
        self, user_id: int, limit: int = 100
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT * FROM compaction_audit
                   WHERE user_id=? ORDER BY created_at DESC LIMIT ?""",
                (user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Export                                                               #
    # ------------------------------------------------------------------ #

    async def export_memory(
        self,
        user_id: int,
        export_types: list[str],
        fmt: str = "json",
    ) -> tuple[bytes, str]:
        """Export memory data. Returns (content_bytes, filename)."""
        data: dict = {}

        async with get_connection() as db:
            if "raw" in export_types:
                cur = await db.execute(
                    "SELECT * FROM chat_history WHERE user_id=? ORDER BY created_at",
                    (user_id,),
                )
                data["raw_conversation"] = [dict(r) for r in await cur.fetchall()]

            if "versions" in export_types:
                cur = await db.execute(
                    "SELECT * FROM memory_versions WHERE user_id=? AND is_active=1",
                    (user_id,),
                )
                data["memory_versions"] = [dict(r) for r in await cur.fetchall()]

            if "semantic" in export_types:
                cur = await db.execute(
                    "SELECT * FROM semantic_memories WHERE user_id=? AND status='active'",
                    (user_id,),
                )
                data["semantic_memory"] = [dict(r) for r in await cur.fetchall()]

            if "importance" in export_types:
                cur = await db.execute(
                    "SELECT * FROM memory_importance_scores WHERE user_id=?",
                    (user_id,),
                )
                data["importance_scores"] = [dict(r) for r in await cur.fetchall()]

            if "audit" in export_types:
                cur = await db.execute(
                    "SELECT * FROM compaction_audit WHERE user_id=?",
                    (user_id,),
                )
                data["compaction_audit"] = [dict(r) for r in await cur.fetchall()]

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        if fmt == "json":
            content = json.dumps(data, indent=2, default=str).encode()
            filename = f"memory_export_{ts}.json"
        elif fmt == "csv":
            import csv, io
            buf = io.StringIO()
            for section, rows in data.items():
                if rows:
                    buf.write(f"\n# {section}\n")
                    writer = csv.DictWriter(buf, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)
            content = buf.getvalue().encode()
            filename = f"memory_export_{ts}.csv"
        elif fmt == "markdown":
            lines = [f"# Memory Export — {ts}\n"]
            for section, rows in data.items():
                lines.append(f"\n## {section.replace('_', ' ').title()}\n")
                for row in rows:
                    for k, v in row.items():
                        lines.append(f"**{k}**: {str(v)[:200]}")
                    lines.append("---")
            content = "\n".join(lines).encode()
            filename = f"memory_export_{ts}.md"
        else:
            content = json.dumps(data, default=str).encode()
            filename = f"memory_export_{ts}.json"

        return content, filename

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #

    async def _create_version(
        self,
        session_id: str,
        user_id: int,
        strategy: str,
        label: str,
        source_messages: list[dict],
        compressed_text: str,
        thread_id: str = "",
        parent_id: str = "",
    ) -> dict:
        raw_text   = _fmt_messages(source_messages)
        tok_raw    = estimate_tokens(raw_text)
        tok_compact = estimate_tokens(compressed_text)
        ratio      = round(tok_compact / max(1, tok_raw), 3)
        vid        = str(uuid.uuid4())

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO memory_versions
                   (version_id, parent_id, session_id, user_id, thread_id,
                    strategy, label, source_messages, compressed_text,
                    token_count_raw, token_count_compact, compression_ratio,
                    message_count)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (vid, parent_id, session_id, user_id, thread_id,
                 strategy, label, json.dumps(source_messages), compressed_text,
                 tok_raw, tok_compact, ratio, len(source_messages)),
            )
            await db.commit()

        await self._audit(
            user_id=user_id,
            action=f"created_{strategy}_version",
            version_id=vid,
            session_id=session_id,
            details={"label": label, "tok_raw": tok_raw, "tok_compact": tok_compact, "ratio": ratio},
        )

        return {
            "version_id":         vid,
            "strategy":           strategy,
            "label":              label,
            "token_count_raw":    tok_raw,
            "token_count_compact": tok_compact,
            "compression_ratio":  ratio,
            "message_count":      len(source_messages),
            "created_at":         datetime.now(timezone.utc).isoformat(),
        }

    async def _audit(
        self,
        user_id: int,
        action: str,
        version_id: str = "",
        session_id: str = "",
        strategy: str = "",
        details: Optional[dict] = None,
    ) -> None:
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO compaction_audit
                       (audit_id, session_id, user_id, action, version_id, strategy, details)
                       VALUES (?,?,?,?,?,?,?)""",
                    (str(uuid.uuid4()), session_id, user_id, action,
                     version_id, strategy, json.dumps(details or {})),
                )
                await db.commit()
        except Exception as exc:
            logger.debug(f"CompactionEngine audit: {exc}")

    @staticmethod
    def _hash_msg(content: str) -> str:
        import hashlib
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    # ── Fallbacks when LLM is unavailable ────────────────────────────────

    @staticmethod
    def _fallback_abstractive(messages: list[dict]) -> str:
        user_msgs = [m["content"] for m in messages if m.get("role") == "user"]
        asst_msgs = [m["content"] for m in messages if m.get("role") == "assistant"]
        return (
            "## Executive Summary\n"
            f"Conversation of {len(messages)} messages.\n\n"
            "## Key User Requests\n"
            + "\n".join(f"- {m[:120]}" for m in user_msgs[:5])
            + "\n\n## Assistant Responses\n"
            + "\n".join(f"- {m[:120]}" for m in asst_msgs[:5])
        )

    @staticmethod
    def _fallback_fact_list(messages: list[dict]) -> str:
        facts = [m["content"][:100] for m in messages
                 if len(m.get("content", "").split()) > 5][:10]
        return json.dumps({"facts": facts, "entities": [], "relationships": []}, indent=2)

    @staticmethod
    def _fallback_task_extract(messages: list[dict]) -> str:
        important = [m["content"] for m in messages
                     if any(sig in m.get("content", "").lower()
                            for sig in ["requirement", "must", "decision", "error"])]
        return "## Requirements\n" + "\n".join(f"- {m[:120]}" for m in important[:8])


compaction_engine = CompactionEngine()
