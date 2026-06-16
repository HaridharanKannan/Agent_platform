"""Agent Training Service — manages sessions, tasks, feedback, knowledge, eval, and deployment."""

from __future__ import annotations

import json
import uuid
from typing import Any

from database.init_db import get_connection
from loguru import logger


class TrainingService:

    # ── Sessions ──────────────────────────────────────────────────────

    async def create_session(
        self, agent_id: str, name: str, description: str, user_id: int
    ) -> dict:
        sid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_sessions
                   (session_id, agent_id, name, description, created_by)
                   VALUES (?, ?, ?, ?, ?)""",
                (sid, agent_id, name, description, user_id),
            )
            await db.commit()
        return {"session_id": sid, "name": name, "status": "active"}

    async def list_sessions(
        self, agent_id: str, status: str | None = None
    ) -> list[dict]:
        async with get_connection() as db:
            if status:
                cur = await db.execute(
                    "SELECT * FROM training_sessions WHERE agent_id=? AND status=?"
                    " ORDER BY created_at DESC",
                    (agent_id, status),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM training_sessions WHERE agent_id=?"
                    " ORDER BY created_at DESC",
                    (agent_id,),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def get_session(self, session_id: str) -> dict | None:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM training_sessions WHERE session_id=?", (session_id,)
            )
            row = await cur.fetchone()
        return dict(row) if row else None

    async def close_session(self, session_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE training_sessions SET status='completed', updated_at=datetime('now')"
                " WHERE session_id=?",
                (session_id,),
            )
            await db.commit()

    async def _update_session_stats(self, db: Any, session_id: str) -> None:
        if not session_id:
            return
        cur = await db.execute(
            """SELECT
                COUNT(*) as total,
                SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) as approved,
                SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) as rejected,
                SUM(CASE WHEN status='pending'  THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status IN ('approved','rejected','edited') THEN 1 ELSE 0 END) as completed
               FROM training_tasks WHERE session_id=?""",
            (session_id,),
        )
        row = await cur.fetchone()
        if not row:
            return
        total = row["total"] or 0
        approved = row["approved"] or 0
        completed = row["completed"] or 0
        accuracy = approved / completed if completed > 0 else 0.0
        await db.execute(
            """UPDATE training_sessions SET
               total_tasks=?, approved_tasks=?, rejected_tasks=?,
               pending_tasks=?, completed_tasks=?, accuracy_score=?,
               updated_at=datetime('now')
               WHERE session_id=?""",
            (
                total, approved, row["rejected"] or 0,
                row["pending"] or 0, completed, accuracy, session_id,
            ),
        )

    # ── Tasks ──────────────────────────────────────────────────────────

    async def add_task(
        self,
        agent_id: str,
        user_input: str,
        agent_response: str,
        confidence_score: float = 0.0,
        reasoning_trace: list | None = None,
        sources_used: list | None = None,
        tools_invoked: list | None = None,
        session_id: str = "",
        thread_id: str = "",
        model_version: str = "",
        agent_version: str = "",
        context: dict | None = None,
    ) -> dict:
        task_id = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_tasks
                   (task_id, session_id, agent_id, user_input, agent_response,
                    confidence_score, reasoning_trace, sources_used, tools_invoked,
                    thread_id, model_version, agent_version, context)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    task_id, session_id, agent_id, user_input, agent_response,
                    confidence_score,
                    json.dumps(reasoning_trace or []),
                    json.dumps(sources_used or []),
                    json.dumps(tools_invoked or []),
                    thread_id, model_version, agent_version,
                    json.dumps(context or {}),
                ),
            )
            if session_id:
                await self._update_session_stats(db, session_id)
            await db.commit()
        return {"task_id": task_id}

    async def get_tasks(
        self,
        agent_id: str,
        status: str | None = None,
        session_id: str | None = None,
        limit: int = 100,
    ) -> list[dict]:
        conditions = ["agent_id=?"]
        params: list[Any] = [agent_id]
        if status and status != "all":
            conditions.append("status=?")
            params.append(status)
        if session_id:
            conditions.append("session_id=?")
            params.append(session_id)
        where = " AND ".join(conditions)
        async with get_connection() as db:
            cur = await db.execute(
                f"SELECT * FROM training_tasks WHERE {where}"
                " ORDER BY created_at DESC LIMIT ?",
                params + [limit],
            )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            for f in ("reasoning_trace", "sources_used", "tools_invoked"):
                try:
                    d[f] = json.loads(d[f])
                except Exception:
                    d[f] = []
            try:
                d["context"] = json.loads(d.get("context", "{}"))
            except Exception:
                d["context"] = {}
            result.append(d)
        return result

    async def get_task(self, task_id: str) -> dict | None:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM training_tasks WHERE task_id=?", (task_id,)
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        for f in ("reasoning_trace", "sources_used", "tools_invoked"):
            try:
                d[f] = json.loads(d[f])
            except Exception:
                d[f] = []
        try:
            d["context"] = json.loads(d.get("context", "{}"))
        except Exception:
            d["context"] = {}
        return d

    async def delete_task(self, task_id: str) -> None:
        """Permanently remove a task from the training queue."""
        async with get_connection() as db:
            # Find the session_id so we can decrement counters
            cur = await db.execute(
                "SELECT session_id, status FROM training_tasks WHERE task_id=?",
                (task_id,),
            )
            row = await cur.fetchone()
            await db.execute("DELETE FROM training_tasks WHERE task_id=?", (task_id,))
            await db.commit()
            if row and row["session_id"]:
                await self._update_session_stats(db, row["session_id"])

    async def delete_tasks_bulk(self, task_ids: list[str]) -> int:
        """Delete multiple tasks. Returns count deleted."""
        if not task_ids:
            return 0
        placeholders = ",".join("?" * len(task_ids))
        session_ids: set[str] = set()
        async with get_connection() as db:
            cur = await db.execute(
                f"SELECT session_id FROM training_tasks WHERE task_id IN ({placeholders})",
                task_ids,
            )
            for r in await cur.fetchall():
                if r["session_id"]:
                    session_ids.add(r["session_id"])
            await db.execute(
                f"DELETE FROM training_tasks WHERE task_id IN ({placeholders})",
                task_ids,
            )
            await db.commit()
            for sid in session_ids:
                await self._update_session_stats(db, sid)
        return len(task_ids)

    # ── Feedback (immutable) ───────────────────────────────────────────

    async def submit_feedback(
        self,
        task_id: str,
        reviewer_id: int,
        decision: str,
        correct_response: str = "",
        comments: str = "",
        failure_category: str = "",
    ) -> dict:
        task = await self.get_task(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")

        fb_id = str(uuid.uuid4())
        status_map = {
            "approve":      "approved",
            "reject":       "rejected",
            "edit_approve": "edited",
            "regenerate":   "pending",
            "escalate":     "escalated",
            "guide":        "pending",
        }
        new_status = status_map.get(decision, "pending")

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_feedback
                   (feedback_id, task_id, agent_id, session_id, user_input, agent_response,
                    correct_response, reviewer_id, reviewer_comments, decision,
                    failure_category, confidence_score, agent_version, model_version, tool_usage)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    fb_id, task_id, task["agent_id"],
                    task.get("session_id", ""),
                    task["user_input"], task["agent_response"],
                    correct_response, reviewer_id, comments, decision,
                    failure_category, task.get("confidence_score", 0.0),
                    task.get("agent_version", ""), task.get("model_version", ""),
                    json.dumps(task.get("tools_invoked", [])),
                ),
            )
            await db.execute(
                "UPDATE training_tasks SET status=?, reviewer_id=?,"
                " reviewed_at=datetime('now') WHERE task_id=?",
                (new_status, reviewer_id, task_id),
            )
            if task.get("session_id"):
                await self._update_session_stats(db, task["session_id"])
            await db.commit()

        import asyncio
        asyncio.ensure_future(
            self._process_feedback(
                fb_id, task, decision, correct_response, failure_category, comments
            )
        )
        return {"feedback_id": fb_id, "status": new_status}

    async def _process_feedback(
        self,
        feedback_id: str,
        task: dict,
        decision: str,
        correct_response: str,
        failure_category: str,
        comments: str,
    ) -> None:
        try:
            from training.learning_engine import learning_engine
            await learning_engine.process_feedback(
                feedback_id=feedback_id,
                agent_id=task["agent_id"],
                user_input=task["user_input"],
                agent_response=task["agent_response"],
                correct_response=correct_response,
                decision=decision,
                failure_category=failure_category,
                comments=comments,
            )
        except Exception as e:
            logger.warning(f"Learning engine error for feedback {feedback_id}: {e}")

    async def get_feedback_history(
        self, agent_id: str, limit: int = 100
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM training_feedback WHERE agent_id=?"
                " ORDER BY timestamp DESC LIMIT ?",
                (agent_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ── Aggregated Stats ───────────────────────────────────────────────

    async def get_stats(self, agent_id: str) -> dict:
        async with get_connection() as db:
            cur = await db.execute(
                """SELECT
                    COUNT(*) as total_tasks,
                    SUM(CASE WHEN status='approved' THEN 1 ELSE 0 END) as approved_tasks,
                    SUM(CASE WHEN status='rejected' THEN 1 ELSE 0 END) as rejected_tasks,
                    SUM(CASE WHEN status='pending'  THEN 1 ELSE 0 END) as pending_tasks,
                    SUM(CASE WHEN status='edited'   THEN 1 ELSE 0 END) as edited_tasks
                   FROM training_tasks WHERE agent_id=?""",
                (agent_id,),
            )
            task_row = dict(await cur.fetchone() or {})

            cur = await db.execute(
                "SELECT COUNT(*) as cnt FROM training_knowledge"
                " WHERE agent_id=? AND is_active=1",
                (agent_id,),
            )
            knowledge_count = dict((await cur.fetchone()) or {}).get("cnt", 0) or 0

            cur = await db.execute(
                "SELECT COUNT(*) as cnt FROM learning_records"
                " WHERE agent_id=? AND is_active=1",
                (agent_id,),
            )
            learning_count = dict((await cur.fetchone()) or {}).get("cnt", 0) or 0

            cur = await db.execute(
                "SELECT accuracy_score FROM eval_results WHERE agent_id=?"
                " ORDER BY run_at DESC LIMIT 1",
                (agent_id,),
            )
            row = await cur.fetchone()
            last_eval_score = float(row["accuracy_score"]) if row else 0.0

            cur = await db.execute(
                "SELECT COUNT(*) as cnt FROM training_feedback"
                " WHERE agent_id=? AND failure_category='tool_error'",
                (agent_id,),
            )
            tool_errors = dict((await cur.fetchone()) or {}).get("cnt", 0) or 0

        approved = task_row.get("approved_tasks") or 0
        rejected = task_row.get("rejected_tasks") or 0
        edited   = task_row.get("edited_tasks") or 0
        completed = approved + rejected + edited
        accuracy     = (approved + edited) / completed if completed > 0 else 0.0
        approval_rate = approved / completed if completed > 0 else 0.0
        kc            = min(knowledge_count / 20.0, 1.0)
        tool_rel      = 1.0 - (tool_errors / max(completed, 1))
        regression    = last_eval_score

        composite = (
            accuracy     * 0.40
            + approval_rate * 0.20
            + kc            * 0.15
            + tool_rel      * 0.15
            + regression    * 0.10
        )

        if composite >= 0.90:
            readiness = "Enterprise Ready"
        elif composite >= 0.80:
            readiness = "Production Ready"
        elif composite >= 0.65:
            readiness = "Ready for Pilot"
        elif composite >= 0.40:
            readiness = "Needs Training"
        else:
            readiness = "Not Ready"

        return {
            **task_row,
            "knowledge_count": knowledge_count,
            "learning_count":  learning_count,
            "last_eval_score": last_eval_score,
            "tool_errors":     tool_errors,
            "accuracy_score":  round(accuracy, 3),
            "composite_score": round(composite, 3),
            "deployment_readiness": readiness,
            "readiness_components": {
                "accuracy":           round(accuracy, 3),
                "approval_rate":      round(approval_rate, 3),
                "knowledge_coverage": round(kc, 3),
                "tool_reliability":   round(tool_rel, 3),
                "regression_score":   round(regression, 3),
            },
        }

    # ── Learning Records ───────────────────────────────────────────────

    async def get_learning_records(
        self, agent_id: str, limit: int = 100
    ) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM learning_records WHERE agent_id=? AND is_active=1"
                " ORDER BY created_at DESC LIMIT ?",
                (agent_id, limit),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def delete_learning_record(self, record_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE learning_records SET is_active=0 WHERE record_id=?",
                (record_id,),
            )
            await db.commit()

    # ── Knowledge Repository ───────────────────────────────────────────

    async def get_knowledge(
        self,
        agent_id: str,
        knowledge_type: str | None = None,
        limit: int = 200,
    ) -> list[dict]:
        async with get_connection() as db:
            if knowledge_type and knowledge_type != "all":
                cur = await db.execute(
                    "SELECT * FROM training_knowledge"
                    " WHERE agent_id=? AND knowledge_type=? AND is_active=1"
                    " ORDER BY created_at DESC LIMIT ?",
                    (agent_id, knowledge_type, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM training_knowledge"
                    " WHERE agent_id=? AND is_active=1"
                    " ORDER BY created_at DESC LIMIT ?",
                    (agent_id, limit),
                )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def add_knowledge(
        self,
        agent_id: str,
        knowledge_type: str,
        title: str,
        content: str,
        user_id: int,
        tags: list | None = None,
    ) -> dict:
        kid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_knowledge
                   (knowledge_id, agent_id, knowledge_type, title, content, tags, created_by)
                   VALUES (?,?,?,?,?,?,?)""",
                (kid, agent_id, knowledge_type, title, content,
                 json.dumps(tags or []), user_id),
            )
            await db.commit()
        return {"knowledge_id": kid, "title": title}

    async def update_knowledge(
        self, knowledge_id: str, title: str, content: str
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE training_knowledge SET title=?, content=?,"
                " updated_at=datetime('now') WHERE knowledge_id=?",
                (title, content, knowledge_id),
            )
            await db.commit()

    async def delete_knowledge(self, knowledge_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE training_knowledge SET is_active=0 WHERE knowledge_id=?",
                (knowledge_id,),
            )
            await db.commit()

    # ── Prompt Overlays ────────────────────────────────────────────────

    async def get_active_overlay(self, agent_id: str) -> dict | None:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM prompt_overlays WHERE agent_id=? AND is_active=1"
                " ORDER BY version DESC LIMIT 1",
                (agent_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        for f in ("rules", "few_shot_examples"):
            try:
                d[f] = json.loads(d[f])
            except Exception:
                d[f] = []
        return d

    async def upsert_overlay(
        self, agent_id: str, rule: str = "", few_shot: dict | None = None
    ) -> None:
        overlay = await self.get_active_overlay(agent_id)
        async with get_connection() as db:
            if overlay:
                rules = overlay["rules"]
                if rule and rule not in rules:
                    rules.append(rule)
                examples = overlay["few_shot_examples"]
                if few_shot:
                    examples.append(few_shot)
                await db.execute(
                    "UPDATE prompt_overlays SET rules=?, few_shot_examples=?"
                    " WHERE overlay_id=?",
                    (json.dumps(rules), json.dumps(examples), overlay["overlay_id"]),
                )
            else:
                oid = str(uuid.uuid4())
                rules = [rule] if rule else []
                examples = [few_shot] if few_shot else []
                await db.execute(
                    """INSERT INTO prompt_overlays
                       (overlay_id, agent_id, version, rules, few_shot_examples)
                       VALUES (?,?,1,?,?)""",
                    (oid, agent_id, json.dumps(rules), json.dumps(examples)),
                )
            await db.commit()

    # ── Evaluation ─────────────────────────────────────────────────────

    async def get_eval_datasets(self, agent_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM eval_datasets WHERE agent_id=? AND is_active=1"
                " ORDER BY created_at DESC",
                (agent_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def create_eval_dataset(
        self, agent_id: str, name: str, description: str, user_id: int
    ) -> dict:
        did = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                "INSERT INTO eval_datasets"
                " (dataset_id, agent_id, name, description, created_by)"
                " VALUES (?,?,?,?,?)",
                (did, agent_id, name, description, user_id),
            )
            await db.commit()
        return {"dataset_id": did, "name": name}

    async def delete_eval_dataset(self, dataset_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE eval_datasets SET is_active=0 WHERE dataset_id=?",
                (dataset_id,),
            )
            await db.commit()

    async def get_eval_questions(self, dataset_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM eval_questions WHERE dataset_id=? AND is_active=1"
                " ORDER BY created_at ASC",
                (dataset_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def add_eval_question(
        self,
        dataset_id: str,
        agent_id: str,
        input_text: str,
        expected_output: str,
        difficulty: str = "medium",
        failure_type: str = "",
        source_task_id: str = "",
        source_feedback_id: str = "",
    ) -> dict:
        qid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO eval_questions
                   (question_id, dataset_id, agent_id, input, expected_output,
                    difficulty_level, failure_type, source_task_id, source_feedback_id)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (qid, dataset_id, agent_id, input_text, expected_output,
                 difficulty, failure_type, source_task_id, source_feedback_id),
            )
            await db.execute(
                "UPDATE eval_datasets SET total_questions=total_questions+1"
                " WHERE dataset_id=?",
                (dataset_id,),
            )
            await db.commit()
        return {"question_id": qid}

    async def delete_eval_question(self, question_id: str) -> None:
        async with get_connection() as db:
            await db.execute(
                "UPDATE eval_questions SET is_active=0 WHERE question_id=?",
                (question_id,),
            )
            await db.commit()

    async def get_eval_results(
        self,
        agent_id: str,
        dataset_id: str | None = None,
        limit: int = 20,
    ) -> list[dict]:
        async with get_connection() as db:
            if dataset_id:
                cur = await db.execute(
                    "SELECT * FROM eval_results WHERE agent_id=? AND dataset_id=?"
                    " ORDER BY run_at DESC LIMIT ?",
                    (agent_id, dataset_id, limit),
                )
            else:
                cur = await db.execute(
                    "SELECT * FROM eval_results WHERE agent_id=?"
                    " ORDER BY run_at DESC LIMIT ?",
                    (agent_id, limit),
                )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["run_details"] = json.loads(d.get("run_details", "[]"))
            except Exception:
                d["run_details"] = []
            result.append(d)
        return result

    async def run_benchmark(
        self, dataset_id: str, agent_id: str, user_id: int
    ) -> dict:
        from agents.agent_definition import load_agent_definition
        from agents.custom_agent import CustomAgentExecutor

        questions = await self.get_eval_questions(dataset_id)
        if not questions:
            return {"error": "No questions in dataset", "accuracy": 0.0}

        defn = await load_agent_definition(agent_id)
        if not defn:
            return {"error": "Agent not found", "accuracy": 0.0}

        executor = CustomAgentExecutor()
        ctx = {
            "user_id": user_id,
            "session_id": "eval",
            "workspace": "default",
            "role": "admin",
        }

        passed = 0
        run_details = []
        for q in questions:
            try:
                response = await executor.run(defn, q["input"], ctx)
                expected_kws = q["expected_output"].lower().split()[:8]
                actual_lower = response.lower()
                matches = sum(1 for kw in expected_kws if kw in actual_lower)
                score = matches / len(expected_kws) if expected_kws else 0.0
                if score >= 0.5:
                    passed += 1
                run_details.append({
                    "question_id": q["question_id"],
                    "input": q["input"][:120],
                    "expected": q["expected_output"][:200],
                    "actual": response[:200],
                    "score": round(score, 2),
                    "passed": score >= 0.5,
                })
            except Exception as e:
                run_details.append({
                    "question_id": q["question_id"],
                    "input": q["input"][:120],
                    "error": str(e),
                    "score": 0.0,
                    "passed": False,
                })

        accuracy = passed / len(questions) if questions else 0.0
        result_id = str(uuid.uuid4())

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO eval_results
                   (result_id, dataset_id, agent_id, run_by, total_questions,
                    passed, failed, accuracy_score, run_details)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    result_id, dataset_id, agent_id, user_id,
                    len(questions), passed, len(questions) - passed,
                    accuracy, json.dumps(run_details),
                ),
            )
            await db.commit()

        return {
            "result_id": result_id,
            "total": len(questions),
            "passed": passed,
            "accuracy": round(accuracy, 3),
            "run_details": run_details,
        }

    # ── Versioning & Deployment ────────────────────────────────────────

    async def get_versions(self, agent_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM agent_training_versions WHERE agent_id=?"
                " ORDER BY version_number DESC",
                (agent_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def create_version(self, agent_id: str, user_id: int) -> dict:
        stats = await self.get_stats(agent_id)
        knowledge = await self.get_knowledge(agent_id)
        overlay = await self.get_active_overlay(agent_id)

        async with get_connection() as db:
            cur = await db.execute(
                "SELECT MAX(version_number) as mx FROM agent_training_versions"
                " WHERE agent_id=?",
                (agent_id,),
            )
            row = await cur.fetchone()
            version_num = ((row["mx"] or 0) if row else 0) + 1

            vid = str(uuid.uuid4())
            comps = stats.get("readiness_components", {})
            await db.execute(
                """INSERT INTO agent_training_versions
                   (version_id, agent_id, version_number, prompt_version,
                    knowledge_snapshot, eval_score, approval_rate,
                    knowledge_coverage, tool_reliability, regression_score,
                    deployment_readiness, created_by)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    vid, agent_id, version_num,
                    overlay["version"] if overlay else 0,
                    json.dumps({"count": len(knowledge)}),
                    comps.get("accuracy", 0.0),
                    comps.get("approval_rate", 0.0),
                    comps.get("knowledge_coverage", 0.0),
                    comps.get("tool_reliability", 0.0),
                    comps.get("regression_score", 0.0),
                    stats.get("deployment_readiness", "Not Ready"),
                    user_id,
                ),
            )
            await db.commit()

        return {
            "version_id": vid,
            "version_number": version_num,
            "readiness": stats.get("deployment_readiness"),
        }

    async def get_deployment_approvals(self, agent_id: str) -> list[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM deployment_approvals WHERE agent_id=?"
                " ORDER BY requested_at DESC",
                (agent_id,),
            )
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def request_deployment(
        self,
        agent_id: str,
        version_id: str,
        target_env: str,
        user_id: int,
    ) -> dict:
        stats = await self.get_stats(agent_id)
        aid = str(uuid.uuid4())
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO deployment_approvals
                   (approval_id, agent_id, version_id, requested_by, target_env,
                    deployment_score, benchmark_results, status)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    aid, agent_id, version_id, user_id, target_env,
                    stats.get("composite_score", 0.0),
                    json.dumps(stats.get("readiness_components", {})),
                    "pending",
                ),
            )
            await db.commit()
        return {"approval_id": aid, "status": "pending"}

    async def process_deployment_approval(
        self,
        approval_id: str,
        decision: str,
        reviewer_id: int,
        notes: str = "",
    ) -> None:
        async with get_connection() as db:
            await db.execute(
                """UPDATE deployment_approvals SET
                   status=?, reviewer_id=?, reviewer_notes=?,
                   reviewed_at=datetime('now')
                   WHERE approval_id=?""",
                (decision, reviewer_id, notes, approval_id),
            )
            if decision == "approved":
                cur = await db.execute(
                    "SELECT version_id FROM deployment_approvals WHERE approval_id=?",
                    (approval_id,),
                )
                row = await cur.fetchone()
                if row:
                    await db.execute(
                        "UPDATE agent_training_versions SET is_deployed=1"
                        " WHERE version_id=?",
                        (row["version_id"],),
                    )
            await db.commit()

    # ── Context-aware task submission (run agent + queue) ──────────────

    async def run_and_queue(
        self,
        agent_id: str,
        user_input: str,
        user_id: int,
        session_id_training: str = "",
    ) -> dict:
        """Run the agent on user_input, capture response+trace, add to queue."""
        from agents.agent_definition import load_agent_definition
        from agents.custom_agent import CustomAgentExecutor

        defn = await load_agent_definition(agent_id)
        if not defn:
            return {"error": "Agent not found"}

        executor = CustomAgentExecutor()
        ctx = {
            "user_id": user_id,
            "session_id": "training",
            "workspace": "default",
            "role": "admin",
        }

        reasoning_trace: list[str] = []
        tools_invoked: list[str] = []
        final_response = ""
        confidence = 0.75

        try:
            async for event in executor.run_agentic(defn, user_input, ctx):
                etype = event.get("type", "")
                content = event.get("content", "")
                if etype == "thought":
                    reasoning_trace.append(f"Thought: {content}")
                elif etype == "tool_call":
                    tools_invoked.append(content)
                    reasoning_trace.append(f"Tool: {content}")
                elif etype == "observation":
                    reasoning_trace.append(f"Observed: {content[:200]}")
                elif etype == "final":
                    final_response = content

            if not final_response:
                final_response = await executor.run(defn, user_input, ctx)

            # Heuristic confidence: penalise for uncertainty markers
            uncertainty_markers = [
                "i'm not sure", "i don't know", "unclear", "uncertain",
                "might", "possibly", "i think", "not certain",
            ]
            resp_lower = final_response.lower()
            hits = sum(1 for m in uncertainty_markers if m in resp_lower)
            confidence = max(0.3, 0.95 - hits * 0.1)

        except Exception as e:
            final_response = f"[Error during execution: {e}]"
            confidence = 0.0

        return await self.add_task(
            agent_id=agent_id,
            user_input=user_input,
            agent_response=final_response,
            confidence_score=confidence,
            reasoning_trace=reasoning_trace,
            tools_invoked=tools_invoked,
            session_id=session_id_training,
            model_version=defn.model or "",
            agent_version=defn.agent_id,
        )


training_service = TrainingService()
