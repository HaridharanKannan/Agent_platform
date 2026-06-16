"""Learning Engine — extracts reusable behavioral rules from human feedback."""

from __future__ import annotations

import uuid
from database.init_db import get_connection
from loguru import logger

# Generalized rule templates keyed by failure category
_FAILURE_RULES: dict[str, str] = {
    "reasoning_error":        "Verify each reasoning step explicitly before stating a conclusion.",
    "tool_error":             "Always validate tool call results before including them in the response.",
    "missing_context":        "Request clarification or retrieve additional context when information is insufficient.",
    "incorrect_calculation":  "Double-check all numerical calculations and unit conversions before responding.",
    "hallucination":          "Only state facts verifiable from available context or retrieved sources.",
    "formatting_issue":       "Strictly follow the specified output format and structure for every response.",
    "policy_violation":       "Review all stated constraints and guardrails before generating a response.",
    "workflow_failure":       "Confirm each workflow step succeeds before proceeding to the next step.",
    "knowledge_gap":          "Acknowledge knowledge limitations explicitly and recommend relevant sources.",
    "api_failure":            "Implement error handling and retries for all external API and tool calls.",
}


class LearningEngine:

    async def process_feedback(
        self,
        feedback_id: str,
        agent_id: str,
        user_input: str,
        agent_response: str,
        correct_response: str,
        decision: str,
        failure_category: str,
        comments: str,
    ) -> None:
        if decision == "approve":
            await self._store_example(
                feedback_id, agent_id, user_input, agent_response, comments
            )
        elif decision in ("reject", "edit_approve"):
            await self._store_correction(
                feedback_id, agent_id, user_input, agent_response,
                correct_response, failure_category, comments,
            )
        elif decision == "guide":
            await self._store_guidance(
                feedback_id, agent_id, user_input, comments
            )

    async def _store_example(
        self,
        feedback_id: str,
        agent_id: str,
        user_input: str,
        agent_response: str,
        comments: str,
    ) -> None:
        kid = str(uuid.uuid4())
        title = f"Approved: {user_input[:60]}"
        content = (
            f"Input: {user_input}\n\n"
            f"Approved Response:\n{agent_response}"
        )
        if comments:
            content += f"\n\nReviewer Notes: {comments}"

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_knowledge
                   (knowledge_id, agent_id, knowledge_type, title,
                    content, source_feedback_id)
                   VALUES (?,?,?,?,?,?)""",
                (kid, agent_id, "example", title, content, feedback_id),
            )
            await db.commit()

        from training.training_service import training_service
        await training_service.upsert_overlay(
            agent_id,
            "",
            {"input": user_input, "output": agent_response, "notes": comments},
        )

    async def _store_correction(
        self,
        feedback_id: str,
        agent_id: str,
        user_input: str,
        agent_response: str,
        correct_response: str,
        failure_category: str,
        comments: str,
    ) -> None:
        base_rule = _FAILURE_RULES.get(
            failure_category,
            "Review and improve response accuracy for this type of request.",
        )
        generalized_rule = base_rule
        if comments:
            generalized_rule = f"{base_rule} Specific guidance: {comments}"

        problem_pattern = (
            f"Category: {failure_category or 'general'} | "
            f"Input: {user_input[:100]}"
        )
        expected_behavior = correct_response or comments or "Provide a more accurate response."

        record_id = str(uuid.uuid4())
        kid = str(uuid.uuid4())

        async with get_connection() as db:
            await db.execute(
                """INSERT INTO learning_records
                   (record_id, agent_id, feedback_id, problem_pattern,
                    expected_behavior, correct_answer, correction_reason,
                    generalized_rule, confidence_impact)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    record_id, agent_id, feedback_id,
                    problem_pattern, expected_behavior,
                    correct_response, comments, generalized_rule, -0.1,
                ),
            )

            knowledge_title = (
                f"Correction [{failure_category or 'general'}]: "
                f"{user_input[:50]}"
            )
            knowledge_content = (
                f"Problem: {problem_pattern}\n\n"
                f"Agent Output:\n{agent_response[:400]}\n\n"
                f"Correct Output:\n{correct_response or '(see reviewer notes)'}\n\n"
                f"Learned Rule: {generalized_rule}\n\n"
                f"Reviewer Notes: {comments}"
            )
            tags_json = f'["{failure_category}"]' if failure_category else "[]"
            await db.execute(
                """INSERT INTO training_knowledge
                   (knowledge_id, agent_id, knowledge_type, title,
                    content, source_feedback_id, tags)
                   VALUES (?,?,?,?,?,?,?)""",
                (kid, agent_id, "correction", knowledge_title,
                 knowledge_content, feedback_id, tags_json),
            )
            await db.commit()

        from training.training_service import training_service
        await training_service.upsert_overlay(agent_id, generalized_rule)

    async def _store_guidance(
        self,
        feedback_id: str,
        agent_id: str,
        user_input: str,
        comments: str,
    ) -> None:
        if not comments:
            return
        kid = str(uuid.uuid4())
        title = f"Guidance: {user_input[:60]}"
        content = f"Input: {user_input}\n\nGuidance Provided:\n{comments}"
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO training_knowledge
                   (knowledge_id, agent_id, knowledge_type, title,
                    content, source_feedback_id)
                   VALUES (?,?,?,?,?,?)""",
                (kid, agent_id, "best_practice", title, content, feedback_id),
            )
            await db.commit()


learning_engine = LearningEngine()
