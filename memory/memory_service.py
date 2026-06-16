"""Central Memory Service — single entry point for all 8 memory layers.

No agent or UI should touch storage directly; all access goes through here.

Layers:
    L1  WorkingMemory    – TTL in-process cache, per-session
    L2  Conversation     – SQLite chat_history table
    L3  SemanticMemory   – ChromaDB observations + SQLite semantic_memories facts
    L4  EpisodicMemory   – SQLite + ChromaDB task episodes
    L5  RAG              – RAG Studio collections via collection_manager
    L6  UserProfile      – Private per-user structured personal details
    L7  SharedTaskPool   – Anonymous successful tasks from ALL users (few-shot examples)
    L8  DomainKnowledge  – Agent-accumulated shared domain facts (continuous learning)
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from loguru import logger

from config import BASE_DIR
from database.init_db import get_connection
from memory.working_memory import working_memory
from memory.semantic_memory import semantic_memory
from memory.episodic_memory import episodic_memory
from memory.user_profile import user_profile_memory
from memory.shared_tasks import shared_task_repo
from memory.domain_knowledge import domain_knowledge_store
from rag.retrieval import retriever


class MemoryService:

    # ------------------------------------------------------------------ #
    # Agent context: load all layers before reasoning                     #
    # ------------------------------------------------------------------ #

    async def load_agent_context(
        self,
        session_id: str,
        user_id: int,
        task: str,
        workspace: str = "default",
        agent_id: str = "",
        memory_config: Optional[dict] = None,
    ) -> dict:
        """Return a unified context dict — L3/L4/L5 run in parallel."""
        import asyncio
        cfg = memory_config or {}
        context: dict = {}

        # L1 – working memory (sync, instant)
        context["working"] = working_memory.get_all(session_id)

        # L2 – recent conversation (fast SQLite read)
        try:
            context["conversation"] = await self._recent_conversation(session_id, limit=8)
        except Exception as exc:
            logger.warning(f"MemoryService L2 load: {exc}")
            context["conversation"] = []

        # L3–L8 — run all six in parallel
        async def _load_semantic():
            if not cfg.get("semantic", True):
                return []
            try:
                return await semantic_memory.search(user_id, task, top_k=5)
            except Exception as exc:
                logger.warning(f"MemoryService L3: {exc}")
                return []

        async def _load_episodic():
            try:
                return await episodic_memory.search_similar(user_id, task, top_k=3)
            except Exception as exc:
                logger.warning(f"MemoryService L4: {exc}")
                return []

        async def _load_rag():
            if not cfg.get("rag", True):
                return []
            try:
                return await retriever.search_unified(task, workspace=workspace)
            except Exception as exc:
                logger.warning(f"MemoryService L5: {exc}")
                return []

        async def _load_user_profile():
            try:
                return await user_profile_memory.get_with_user_info(user_id)
            except Exception as exc:
                logger.warning(f"MemoryService L6: {exc}")
                return {}

        async def _load_shared_tasks():
            if not cfg.get("shared_tasks", True):
                return []
            try:
                domain = agent_id.replace("_node", "").replace("_agent", "") if agent_id else ""
                return await shared_task_repo.find_similar(task, domain=domain, top_k=3)
            except Exception as exc:
                logger.warning(f"MemoryService L7: {exc}")
                return []

        async def _load_domain_knowledge():
            if not cfg.get("domain_knowledge", True):
                return []
            try:
                domain = agent_id.replace("_node", "").replace("_agent", "") if agent_id else ""
                return await domain_knowledge_store.search(
                    task, agent_id=agent_id, domain=domain, top_k=5
                )
            except Exception as exc:
                logger.warning(f"MemoryService L8: {exc}")
                return []

        from config import settings as _s
        _mem_model = _s.embeddings.model
        logger.debug(
            f"[MemoryService] L3/L4 use memory-store model '{_mem_model}' | "
            f"L5 RAG uses each collection's own index model"
        )
        sem, epi, rag, profile, shared, dk = await asyncio.gather(
            _load_semantic(),
            _load_episodic(),
            _load_rag(),
            _load_user_profile(),
            _load_shared_tasks(),
            _load_domain_knowledge(),
        )
        context["semantic"]          = sem
        context["episodic"]          = epi
        context["rag"]               = rag
        context["user_profile"]      = profile
        context["shared_tasks"]      = shared
        context["domain_knowledge"]  = dk

        return context

    # ------------------------------------------------------------------ #
    # Agent context: save all layers after execution                      #
    # ------------------------------------------------------------------ #

    async def save_agent_context(
        self,
        session_id: str,
        user_id: int,
        task: str,
        response: str,
        tool_results: Optional[list] = None,
        workspace: str = "default",
        agent_id: str = "",
    ) -> None:
        """Persist relevant execution data after an agent turn completes."""

        # L1 – update working memory with last result
        working_memory.set(session_id, "last_task", task[:300])
        working_memory.set(session_id, "last_response", response[:500] if response else "")

        # L4 – store episode
        try:
            await episodic_memory.store(
                user_id=user_id,
                task=task,
                context={"workspace": workspace},
                actions=tool_results or [],
                outcome=response[:1000] if response else "",
                outcome_quality="success" if response else "neutral",
                agent_id=agent_id,
                session_id=session_id,
            )
        except Exception as exc:
            logger.warning(f"MemoryService episode store: {exc}")

        # L3 – store a semantic observation summarising the exchange
        try:
            if response and len(response) > 60:
                await semantic_memory.store(
                    user_id=user_id,
                    content=f"Task: {task[:200]}\nSummary: {response[:400]}",
                    metadata={"agent_id": agent_id, "source": "agent_turn"},
                )
        except Exception as exc:
            logger.warning(f"MemoryService semantic store: {exc}")

        # L6 – auto-enrich user profile: update domain expertise + activity counters
        try:
            await user_profile_memory.auto_enrich(
                user_id=user_id,
                agent_id=agent_id,
                task=task,
                response=response,
                tool_results=tool_results,
            )
        except Exception as exc:
            logger.warning(f"MemoryService L6 auto-enrich: {exc}")

        # L7 – contribute to shared task pool when outcome looks successful
        try:
            if response and len(response) > 80 and tool_results:
                domain = agent_id.replace("_node", "").replace("_agent", "") if agent_id else "general"
                # Build a clean tool sequence summary (no raw data blobs)
                tool_seq = []
                for tr in (tool_results or []):
                    if isinstance(tr, dict):
                        call = tr.get("call", "")
                        result_preview = str(tr.get("result", ""))[:120]
                        tool_seq.append({"tool": call[:80], "result_preview": result_preview})
                # Score heuristic: longer response + more tools = better outcome
                score = min(1.0, 0.7 + len(tool_seq) * 0.05 + min(len(response), 500) / 5000)
                await shared_task_repo.contribute(
                    task_description=task,
                    outcome_summary=response[:600],
                    agent_id=agent_id,
                    domain=domain,
                    tool_sequence=tool_seq,
                    quality_score=score,
                    contributed_by=user_id,
                    is_anonymous=True,
                )
        except Exception as exc:
            logger.warning(f"MemoryService L7 contribute: {exc}")

        # L8 – extract and store domain knowledge from successful tool calls
        try:
            if response and tool_results and agent_id:
                domain = agent_id.replace("_node", "").replace("_agent", "") if agent_id else "general"
                for tr in (tool_results or []):
                    if not isinstance(tr, dict):
                        continue
                    call_str = tr.get("call", "")
                    result   = str(tr.get("result", ""))
                    if not call_str or "[Error" in result or "error" in result.lower()[:50]:
                        continue
                    # Extract tool name as the knowledge title
                    tool_name = call_str.split("(")[0].strip()
                    if not tool_name:
                        continue
                    await domain_knowledge_store.learn(
                        agent_id=agent_id,
                        domain=domain,
                        category="api_pattern",
                        title=f"{tool_name} — successful call pattern",
                        content=(
                            f"Call: {call_str[:300]}\n"
                            f"Task context: {task[:200]}\n"
                            f"Result preview: {result[:200]}"
                        ),
                        source_task_id="",
                        confidence=1.0,
                    )
        except Exception as exc:
            logger.warning(f"MemoryService L8 learn: {exc}")

    # ------------------------------------------------------------------ #
    # Explicit storage helpers                                            #
    # ------------------------------------------------------------------ #

    async def store_message(
        self,
        session_id: str,
        user_id: int,
        role: str,
        content: str,
        thread_id: str = "",
        metadata: Optional[dict] = None,
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO chat_history
                   (thread_id, session_id, user_id, role, content, metadata)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (thread_id, session_id, user_id, role, content,
                 json.dumps(metadata or {})),
            )
            await db.commit()

    async def store_fact(
        self,
        user_id: int,
        fact: str,
        memory_type: str = "fact",
        confidence: float = 1.0,
        agent_id: str = "",
        source: str = "",
        tags: Optional[list] = None,
    ) -> str:
        memory_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO semantic_memories
                   (memory_id, user_id, agent_id, memory_type, content,
                    confidence, source, tags)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (memory_id, user_id, agent_id, memory_type, fact,
                 confidence, source, json.dumps(tags or [])),
            )
            await db.commit()
        await semantic_memory.store(
            user_id=user_id,
            content=fact,
            metadata={
                "memory_id": memory_id,
                "type": memory_type,
                "confidence": str(confidence),
                "agent_id": agent_id,
            },
        )
        await self._audit("store", "semantic", memory_id, user_id=user_id, agent_id=agent_id)
        return memory_id

    async def search_facts(
        self,
        user_id: int,
        query: str,
        top_k: int = 10,
        memory_type: Optional[str] = None,
    ) -> list[dict]:
        """Search semantic facts — vector search + optional type filter."""
        results = await semantic_memory.search(user_id, query, top_k=top_k)
        if memory_type:
            results = [r for r in results if r.get("metadata", {}).get("type") == memory_type]
        return results

    # ------------------------------------------------------------------ #
    # Analytics / stats                                                   #
    # ------------------------------------------------------------------ #

    async def get_stats(self, user_id: Optional[int] = None) -> dict:
        """Aggregate statistics across all memory layers."""
        stats: dict = {}

        # L1 working memory
        stats["working"] = working_memory.stats()

        async with get_connection() as db:
            # L2 conversation
            q = "SELECT COUNT(*) AS cnt FROM chat_history"
            args: tuple = ()
            if user_id:
                q += " WHERE user_id = ?"
                args = (user_id,)
            cur = await db.execute(q, args)
            stats["total_messages"] = (await cur.fetchone())["cnt"]

            # L3 semantic facts
            q = "SELECT COUNT(*) AS cnt FROM semantic_memories WHERE status = 'active'"
            args = ()
            if user_id:
                q += " AND user_id = ?"
                args = (user_id,)
            cur = await db.execute(q, args)
            stats["total_facts"] = (await cur.fetchone())["cnt"]

            # L4 episodes
            q = "SELECT COUNT(*) AS cnt FROM episodic_memories"
            args = ()
            if user_id:
                q += " WHERE user_id = ?"
                args = (user_id,)
            cur = await db.execute(q, args)
            stats["total_episodes"] = (await cur.fetchone())["cnt"]

            # L5 documents / knowledge
            q = "SELECT COUNT(*) AS cnt, COALESCE(SUM(chunk_count),0) AS chunks FROM documents WHERE indexed = 1"
            args = ()
            if user_id:
                q += " AND user_id = ?"
                args = (user_id,)
            cur = await db.execute(q, args)
            row = await cur.fetchone()
            stats["indexed_documents"] = row["cnt"]
            stats["total_chunks"] = row["chunks"]

            # Knowledge bases
            cur = await db.execute("SELECT COUNT(*) AS cnt FROM knowledge_bases")
            stats["knowledge_bases"] = (await cur.fetchone())["cnt"]

        return stats

    async def get_daily_stats(self, days: int = 30) -> list[dict]:
        """Return per-day message counts for analytics chart."""
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT date(created_at) AS day, COUNT(*) AS cnt
                   FROM chat_history
                   WHERE created_at >= datetime('now', ?)
                   GROUP BY day ORDER BY day""",
                (f"-{days} days",),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Conversation helpers                                                #
    # ------------------------------------------------------------------ #

    async def _recent_conversation(self, session_id: str, limit: int = 8) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT role, content, created_at FROM chat_history
                   WHERE session_id = ?
                   ORDER BY created_at DESC LIMIT ?""",
                (session_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in reversed(rows)]

    async def get_conversations(
        self,
        user_id: int,
        limit: int = 50,
        offset: int = 0,
        search: str = "",
    ) -> list[dict]:
        async with get_connection() as db:
            if search:
                cur = await db.execute(
                    """SELECT thread_id, session_id, role, content, created_at
                       FROM chat_history
                       WHERE user_id = ? AND content LIKE ?
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, f"%{search}%", limit, offset),
                )
            else:
                cur = await db.execute(
                    """SELECT thread_id, session_id, role, content, created_at
                       FROM chat_history
                       WHERE user_id = ?
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, limit, offset),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_thread(self, thread_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT role, content, created_at FROM chat_history
                   WHERE thread_id = ? ORDER BY created_at""",
                (thread_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Semantic facts CRUD                                                 #
    # ------------------------------------------------------------------ #

    async def list_facts(
        self,
        user_id: int,
        limit: int = 100,
        offset: int = 0,
        memory_type: Optional[str] = None,
    ) -> list[dict]:
        async with get_connection() as db:
            if memory_type:
                cur = await db.execute(
                    """SELECT * FROM semantic_memories
                       WHERE user_id = ? AND memory_type = ? AND status = 'active'
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, memory_type, limit, offset),
                )
            else:
                cur = await db.execute(
                    """SELECT * FROM semantic_memories
                       WHERE user_id = ? AND status = 'active'
                       ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                    (user_id, limit, offset),
                )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["tags"] = json.loads(d.get("tags", "[]"))
            except Exception:
                pass
            result.append(d)
        return result

    async def delete_fact(self, memory_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE semantic_memories SET status = 'archived' WHERE memory_id = ?",
                (memory_id,),
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Memory audit                                                        #
    # ------------------------------------------------------------------ #

    async def _audit(
        self,
        action: str,
        memory_type: str,
        object_id: str,
        user_id: Optional[int] = None,
        agent_id: str = "",
        details: Optional[dict] = None,
    ) -> None:
        try:
            async with get_connection() as db:
                await db.execute(
                    """INSERT INTO memory_audit
                       (user_id, agent_id, action, memory_type, object_id, details)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (user_id, agent_id, action, memory_type, object_id,
                     json.dumps(details or {})),
                )
                await db.commit()
        except Exception:
            pass

    async def get_audit_log(self, limit: int = 100, memory_type: Optional[str] = None) -> list[dict]:
        async with get_connection() as db:
            if memory_type:
                cur = await db.execute(
                    """SELECT * FROM memory_audit WHERE memory_type = ?
                       ORDER BY timestamp DESC LIMIT ?""",
                    (memory_type, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM memory_audit ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ #
    # Retention policies                                                  #
    # ------------------------------------------------------------------ #

    async def list_policies(self) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute("SELECT * FROM memory_policies ORDER BY name")
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def upsert_policy(
        self,
        name: str,
        memory_type: str,
        retention_days: int = 90,
        max_items: Optional[int] = None,
        auto_archive: bool = False,
        auto_delete: bool = False,
        classification: str = "internal",
        policy_id: Optional[str] = None,
    ) -> str:
        pid = policy_id or str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO memory_policies
                   (policy_id, name, memory_type, retention_days, max_items,
                    auto_archive, auto_delete, classification)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(policy_id) DO UPDATE SET
                     name=excluded.name, retention_days=excluded.retention_days,
                     max_items=excluded.max_items, auto_archive=excluded.auto_archive,
                     auto_delete=excluded.auto_delete, classification=excluded.classification,
                     updated_at=datetime('now')""",
                (pid, name, memory_type, retention_days, max_items,
                 int(auto_archive), int(auto_delete), classification),
            )
            await db.commit()
        return pid

    async def delete_policy(self, policy_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM memory_policies WHERE policy_id = ?", (policy_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Backup / Restore                                                    #
    # ------------------------------------------------------------------ #

    async def create_backup(self, backup_dir=None) -> str:
        """Create a ZIP backup of all storage.  Returns the file path."""
        import zipfile
        import shutil
        from pathlib import Path

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_dir = Path(backup_dir) if backup_dir else BASE_DIR / "storage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        zip_path = backup_dir / f"memory_backup_{ts}.zip"

        storage_root = BASE_DIR / "storage"
        with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
            for item in storage_root.rglob("*"):
                if item.is_file():
                    try:
                        zf.write(item, item.relative_to(BASE_DIR))
                    except Exception:
                        pass

        logger.info(f"Memory backup created: {zip_path}")
        return str(zip_path)

    async def restore_backup(self, zip_path: str) -> bool:
        """Restore storage from a backup ZIP. Returns True on success."""
        import zipfile
        from pathlib import Path

        zp = Path(zip_path)
        if not zp.exists():
            return False
        try:
            with zipfile.ZipFile(str(zp), "r") as zf:
                zf.extractall(str(BASE_DIR))
            logger.info(f"Memory restored from: {zip_path}")
            return True
        except Exception as exc:
            logger.error(f"Restore failed: {exc}")
            return False

    async def list_backups(self) -> list[dict]:
        from pathlib import Path
        backup_dir = BASE_DIR / "storage" / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        result = []
        for f in sorted(backup_dir.glob("memory_backup_*.zip"), reverse=True):
            stat = f.stat()
            result.append({
                "filename": f.name,
                "path": str(f),
                "size_mb": round(stat.st_size / 1_048_576, 2),
                "created_at": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
            })
        return result

<<<<<<< HEAD
    # ------------------------------------------------------------------ #
    # Semantic memory — full CRUD                                         #
    # ------------------------------------------------------------------ #

    async def get_fact(self, memory_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM semantic_memories WHERE memory_id = ?", (memory_id,)
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def update_fact(
        self,
        memory_id: str,
        content: Optional[str] = None,
        memory_type: Optional[str] = None,
        confidence: Optional[float] = None,
        tags: Optional[list] = None,
    ) -> bool:
        parts, vals = [], []
        if content is not None:
            parts.append("content = ?");      vals.append(content)
        if memory_type is not None:
            parts.append("memory_type = ?");  vals.append(memory_type)
        if confidence is not None:
            parts.append("confidence = ?");   vals.append(confidence)
        if tags is not None:
            parts.append("tags = ?");         vals.append(json.dumps(tags))
        if not parts:
            return False
        parts.append("updated_at = datetime('now')")
        vals.append(memory_id)
        async with get_connection() as db:
            await db.execute(
                f"UPDATE semantic_memories SET {', '.join(parts)} WHERE memory_id = ?",
                tuple(vals),
            )
            await db.commit()
        return True

    async def hard_delete_fact(self, memory_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM semantic_memories WHERE memory_id = ?", (memory_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Episodic memory — full detail                                       #
    # ------------------------------------------------------------------ #

    async def get_episode_detail(self, episode_id: str) -> Optional[dict]:
        from memory.episodic_memory import episodic_memory
        return await episodic_memory.get_episode(episode_id)

    async def delete_episode(self, episode_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM episodic_memories WHERE episode_id = ?", (episode_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # Conversation threads                                                #
    # ------------------------------------------------------------------ #

    async def list_threads(self, user_id: int, limit: int = 50) -> list[dict]:
        """Return distinct threads for a user with title + message count."""
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT thread_id,
                          MIN(CASE WHEN role='user' THEN content END) AS first_message,
                          COUNT(*) AS message_count,
                          MAX(created_at) AS last_activity
                   FROM chat_history
                   WHERE user_id = ?
                   GROUP BY thread_id
                   ORDER BY last_activity DESC
                   LIMIT ?""",
                (user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_thread(self, thread_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT * FROM chat_history
                   WHERE thread_id = ?
                   ORDER BY created_at ASC""",
                (thread_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def delete_thread(self, thread_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM chat_history WHERE thread_id = ?", (thread_id,)
            )
            await db.commit()

    async def update_message(self, message_id: int, content: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE chat_history SET content = ? WHERE id = ?", (content, message_id)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # L6 — User Profile                                                   #
    # ------------------------------------------------------------------ #

    async def get_user_profile(self, user_id: int) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
            )
            row = await cur.fetchone()
        if not row:
            return {"user_id": user_id, "display_name": "", "role_title": "",
                    "domain_expertise": "[]", "communication_style": "professional",
                    "preferences": "{}", "custom_fields": "{}"}
        return dict(row)

    async def update_user_profile(self, user_id: int, data: dict) -> bool:
        now = datetime.utcnow().isoformat()
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO user_profiles
                   (user_id, display_name, role_title, domain_expertise,
                    communication_style, preferences, custom_fields, updated_at)
                   VALUES (?,?,?,?,?,?,?,?)
                   ON CONFLICT(user_id) DO UPDATE SET
                     display_name=excluded.display_name,
                     role_title=excluded.role_title,
                     domain_expertise=excluded.domain_expertise,
                     communication_style=excluded.communication_style,
                     preferences=excluded.preferences,
                     custom_fields=excluded.custom_fields,
                     updated_at=excluded.updated_at""",
                (user_id,
                 data.get("display_name", ""),
                 data.get("role_title", ""),
                 json.dumps(data.get("domain_expertise", [])),
                 data.get("communication_style", "professional"),
                 json.dumps(data.get("preferences", {})),
                 json.dumps(data.get("custom_fields", {})),
                 now),
            )
            await db.commit()
        return True

    # ------------------------------------------------------------------ #
    # L7 — Shared Tasks                                                   #
    # ------------------------------------------------------------------ #

    async def list_shared_tasks(
        self,
        domain: Optional[str] = None,
        quality_min: float = 0.0,
        limit: int = 100,
    ) -> list[dict]:
        async with get_connection() as db:
            if domain:
                cur = await db.execute(
                    """SELECT * FROM shared_tasks
                       WHERE domain = ? AND quality_score >= ?
                       ORDER BY quality_score DESC LIMIT ?""",
                    (domain, quality_min, limit),
                )
            else:
                cur = await db.execute(
                    """SELECT * FROM shared_tasks
                       WHERE quality_score >= ?
                       ORDER BY quality_score DESC LIMIT ?""",
                    (quality_min, limit),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def delete_shared_task(self, task_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM shared_tasks WHERE task_id = ?", (task_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # L8 — Domain Knowledge                                              #
    # ------------------------------------------------------------------ #

    async def list_domain_knowledge(
        self,
        agent_id: Optional[str] = None,
        domain: Optional[str] = None,
        limit: int = 200,
    ) -> list[dict]:
        async with get_connection() as db:
            conditions, vals = [], []
            if agent_id:
                conditions.append("agent_id = ?"); vals.append(agent_id)
            if domain:
                conditions.append("domain = ?");   vals.append(domain)
            where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            vals.append(limit)
            cur = await db.execute(
                f"SELECT * FROM domain_knowledge {where} ORDER BY usage_count DESC, created_at DESC LIMIT ?",
                tuple(vals),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_domain_knowledge_item(self, knowledge_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM domain_knowledge WHERE knowledge_id = ?", (knowledge_id,)
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def update_domain_knowledge(
        self,
        knowledge_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        confidence: Optional[float] = None,
        verified: Optional[bool] = None,
    ) -> bool:
        parts, vals = [], []
        if title is not None:
            parts.append("title = ?");       vals.append(title)
        if content is not None:
            parts.append("content = ?");     vals.append(content)
        if confidence is not None:
            parts.append("confidence = ?");  vals.append(confidence)
        if verified is not None:
            parts.append("verified = ?");    vals.append(int(verified))
        if not parts:
            return False
        parts.append("updated_at = datetime('now')")
        vals.append(knowledge_id)
        async with get_connection() as db:
            await db.execute(
                f"UPDATE domain_knowledge SET {', '.join(parts)} WHERE knowledge_id = ?",
                tuple(vals),
            )
            await db.commit()
        return True

    async def delete_domain_knowledge(self, knowledge_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM domain_knowledge WHERE knowledge_id = ?", (knowledge_id,)
            )
            await db.commit()

    # ------------------------------------------------------------------ #
    # General key-value memory (memory table)                            #
    # ------------------------------------------------------------------ #

    async def list_kv_memory(self, user_id: int, limit: int = 200) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT * FROM memory WHERE user_id = ?
                   ORDER BY updated_at DESC LIMIT ?""",
                (user_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def update_kv_memory(self, user_id: int, key: str, value: str) -> None:
        now = datetime.utcnow().isoformat()
        async with get_connection() as db:
            await db.execute(
                """UPDATE memory SET value = ?, updated_at = ?
                   WHERE user_id = ? AND key = ?""",
                (value, now, user_id, key),
            )
            await db.commit()

    async def delete_kv_memory(self, user_id: int, key: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM memory WHERE user_id = ? AND key = ?", (user_id, key)
            )
            await db.commit()

=======
>>>>>>> origin/main

memory_service = MemoryService()
