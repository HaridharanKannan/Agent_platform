"""Workflow template system with built-in templates and user templates."""

from __future__ import annotations

import json
import uuid
from typing import Optional

from loguru import logger

from database.init_db import get_connection


# ── Built-in templates ────────────────────────────────────────────────────────

BUILTIN_TEMPLATES = [
    {
        "template_id": "tpl-simple-agent",
        "name": "Simple Agent",
        "description": "Basic single-agent workflow: Start → Agent → End",
        "category": "Agent",
        "tags": ["agent", "basic", "starter"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start", "type": "start", "label": "Start", "position": {"x": 80, "y": 200}, "config": {}},
                {"id": "n-agent", "type": "agent", "label": "AI Agent", "position": {"x": 320, "y": 200},
                 "config": {"system_prompt": "You are a helpful AI assistant.", "model": "", "agent_id": ""}},
                {"id": "n-end", "type": "end", "label": "End", "position": {"x": 560, "y": 200}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start", "source_handle": "output", "target": "n-agent", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-agent", "source_handle": "output", "target": "n-end", "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 1},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-rag-pipeline",
        "name": "RAG Research Pipeline",
        "description": "Retrieval-augmented generation: search knowledge base, build context, generate answer",
        "category": "RAG",
        "tags": ["rag", "research", "knowledge"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",    "type": "start",           "label": "Start",           "position": {"x": 60,  "y": 200}, "config": {}},
                {"id": "n-rag",      "type": "rag_retrieval",   "label": "RAG Retrieval",   "position": {"x": 280, "y": 200}, "config": {"top_k": 5, "workspace": ""}},
                {"id": "n-ctx",      "type": "rag_context_builder","label":"Context Builder","position": {"x": 500, "y": 200}, "config": {"prefix": "Context:\n", "max_length": 2000}},
                {"id": "n-llm",      "type": "llm",             "label": "LLM Answer",      "position": {"x": 720, "y": 200}, "config": {"model": "", "system_prompt": "Use the provided context to answer the question accurately.", "temperature": 0.3}},
                {"id": "n-end",      "type": "end",             "label": "End",             "position": {"x": 940, "y": 200}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start", "source_handle": "output", "target": "n-rag",   "target_handle": "input",   "label": "", "condition": ""},
                {"id": "e-2", "source": "n-rag",   "source_handle": "context","target": "n-ctx",   "target_handle": "input",   "label": "", "condition": ""},
                {"id": "e-3", "source": "n-ctx",   "source_handle": "context","target": "n-llm",   "target_handle": "input",   "label": "", "condition": ""},
                {"id": "e-4", "source": "n-llm",   "source_handle": "output", "target": "n-end",   "target_handle": "input",   "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.85},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-approval",
        "name": "Human Approval Workflow",
        "description": "Agent generates output, requires human approval before proceeding",
        "category": "Approval",
        "tags": ["approval", "human-in-loop", "governance"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",    "type": "start",    "label": "Start",    "position": {"x": 60,  "y": 200}, "config": {}},
                {"id": "n-agent",    "type": "agent",    "label": "AI Agent", "position": {"x": 280, "y": 200}, "config": {"system_prompt": "Complete the assigned task.", "model": ""}},
                {"id": "n-approval", "type": "approval", "label": "Approval Gate", "position": {"x": 500, "y": 200}, "config": {"message": "Please review the AI output and approve or reject."}},
                {"id": "n-success",  "type": "llm",      "label": "Process Approved", "position": {"x": 720, "y": 120}, "config": {"system_prompt": "The output was approved. Proceed with the next steps."}},
                {"id": "n-reject",   "type": "agent",    "label": "Revise Output", "position": {"x": 720, "y": 280}, "config": {"system_prompt": "The previous output was rejected. Please revise it."}},
                {"id": "n-end",      "type": "end",      "label": "End", "position": {"x": 960, "y": 200}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start",    "source_handle": "output",   "target": "n-agent",   "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-agent",    "source_handle": "output",   "target": "n-approval","target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-approval", "source_handle": "approved", "target": "n-success", "target_handle": "input", "label": "approved", "condition": "approved"},
                {"id": "e-4", "source": "n-approval", "source_handle": "rejected", "target": "n-reject",  "target_handle": "input", "label": "rejected", "condition": "rejected"},
                {"id": "e-5", "source": "n-success",  "source_handle": "output",   "target": "n-end",     "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-6", "source": "n-reject",   "source_handle": "output",   "target": "n-end",     "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.8},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-multi-agent-debate",
        "name": "Multi-Agent Debate",
        "description": "Two agents generate competing answers, a reviewer selects the best",
        "category": "Multi-Agent",
        "tags": ["multi-agent", "debate", "review"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",    "type": "start",           "label": "Start",       "position": {"x": 60,  "y": 280}, "config": {}},
                {"id": "n-agent1",   "type": "research_agent",  "label": "Researcher A","position": {"x": 280, "y": 160}, "config": {"system_prompt": "You are Research Agent A. Provide a comprehensive analysis."}},
                {"id": "n-agent2",   "type": "research_agent",  "label": "Researcher B","position": {"x": 280, "y": 400}, "config": {"system_prompt": "You are Research Agent B. Provide an alternative perspective."}},
                {"id": "n-reviewer", "type": "reviewer_agent",  "label": "Reviewer",    "position": {"x": 540, "y": 280}, "config": {"system_prompt": "Compare both analyses and synthesize the best answer."}},
                {"id": "n-end",      "type": "end",             "label": "End",         "position": {"x": 760, "y": 280}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start",    "source_handle": "output",   "target": "n-agent1",  "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-start",    "source_handle": "output",   "target": "n-agent2",  "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-agent1",   "source_handle": "findings", "target": "n-reviewer","target_handle": "input", "label": "", "condition": ""},
                {"id": "e-4", "source": "n-agent2",   "source_handle": "findings", "target": "n-reviewer","target_handle": "input", "label": "", "condition": ""},
                {"id": "e-5", "source": "n-reviewer", "source_handle": "approved", "target": "n-end",     "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.9},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-data-pipeline",
        "name": "Data Processing Pipeline",
        "description": "File ingestion → code transform → database storage",
        "category": "Data Processing",
        "tags": ["data", "etl", "automation"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",  "type": "start",         "label": "Start",        "position": {"x": 60,  "y": 200}, "config": {}},
                {"id": "n-file",   "type": "file_tool",     "label": "Read File",    "position": {"x": 280, "y": 200}, "config": {"operation": "read", "path": ""}},
                {"id": "n-code",   "type": "python_tool",   "label": "Transform",    "position": {"x": 500, "y": 200}, "config": {"code": "# Process state['current_output']\nresult = state.get('current_output', '')"}},
                {"id": "n-db",     "type": "database_tool", "label": "Store Data",   "position": {"x": 720, "y": 200}, "config": {"query": ""}},
                {"id": "n-end",    "type": "end",           "label": "End",          "position": {"x": 940, "y": 200}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start", "source_handle": "output", "target": "n-file", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-file",  "source_handle": "output", "target": "n-code", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-code",  "source_handle": "output", "target": "n-db",   "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-4", "source": "n-db",    "source_handle": "rows",   "target": "n-end",  "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.85},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-conditional-routing",
        "name": "Conditional Routing",
        "description": "Route workflow based on a condition: true path and false path",
        "category": "Automation",
        "tags": ["routing", "condition", "logic"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",   "type": "start",     "label": "Start",      "position": {"x": 60,  "y": 240}, "config": {}},
                {"id": "n-agent",   "type": "agent",     "label": "Agent",      "position": {"x": 260, "y": 240}, "config": {"system_prompt": "Analyze the input and produce output."}},
                {"id": "n-cond",    "type": "condition", "label": "Quality Check","position": {"x": 460, "y": 240}, "config": {"expression": "len(state.get('current_output','')) > 100"}},
                {"id": "n-success", "type": "llm",       "label": "Format Output","position": {"x": 660, "y": 140}, "config": {"system_prompt": "Format the result nicely."}},
                {"id": "n-retry",   "type": "agent",     "label": "Retry Agent", "position": {"x": 660, "y": 340}, "config": {"system_prompt": "The previous response was too short. Expand it significantly."}},
                {"id": "n-end",     "type": "end",       "label": "End",         "position": {"x": 880, "y": 240}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start",   "source_handle": "output", "target": "n-agent",   "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-agent",   "source_handle": "output", "target": "n-cond",    "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-cond",    "source_handle": "true",   "target": "n-success", "target_handle": "input", "label": "pass", "condition": "true"},
                {"id": "e-4", "source": "n-cond",    "source_handle": "false",  "target": "n-retry",   "target_handle": "input", "label": "retry","condition": "false"},
                {"id": "e-5", "source": "n-success", "source_handle": "output", "target": "n-end",     "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-6", "source": "n-retry",   "source_handle": "output", "target": "n-end",     "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.85},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-memory-agent",
        "name": "Memory-Enhanced Agent",
        "description": "Agent that reads from and writes to persistent memory",
        "category": "Knowledge Management",
        "tags": ["memory", "agent", "persistent"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",   "type": "start",          "label": "Start",        "position": {"x": 60,  "y": 200}, "config": {}},
                {"id": "n-mem-r",   "type": "memory_retrieve","label": "Load Memory",  "position": {"x": 260, "y": 200}, "config": {"key": "agent_context"}},
                {"id": "n-agent",   "type": "agent",          "label": "Agent",        "position": {"x": 480, "y": 200}, "config": {"system_prompt": "Use the loaded memory context to respond."}},
                {"id": "n-mem-w",   "type": "memory_store",   "label": "Save Memory",  "position": {"x": 700, "y": 200}, "config": {"key": "agent_context", "value": "{{current_output}}"}},
                {"id": "n-end",     "type": "end",            "label": "End",          "position": {"x": 920, "y": 200}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start", "source_handle": "output", "target": "n-mem-r", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-mem-r", "source_handle": "output", "target": "n-agent", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-agent", "source_handle": "output", "target": "n-mem-w", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-4", "source": "n-mem-w", "source_handle": "output", "target": "n-end",   "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.85},
            "groups": [], "sticky_notes": [],
        }),
    },
    {
        "template_id": "tpl-planner-executor",
        "name": "Planner + Executor Pattern",
        "description": "Planner agent creates a plan, developer agent executes it, reviewer validates",
        "category": "Multi-Agent",
        "tags": ["planner", "executor", "multi-agent", "enterprise"],
        "graph_json": json.dumps({
            "nodes": [
                {"id": "n-start",   "type": "start",          "label": "Start",           "position": {"x": 60,  "y": 260}, "config": {}},
                {"id": "n-plan",    "type": "planner_agent",  "label": "Planner",         "position": {"x": 260, "y": 260}, "config": {"system_prompt": "Create a detailed step-by-step plan to accomplish the task."}},
                {"id": "n-dev",     "type": "developer_agent","label": "Developer",       "position": {"x": 480, "y": 260}, "config": {"system_prompt": "Execute the plan provided. Implement all steps."}},
                {"id": "n-review",  "type": "reviewer_agent", "label": "Reviewer",        "position": {"x": 700, "y": 260}, "config": {"system_prompt": "Review the implementation against the plan. Approve if satisfactory."}},
                {"id": "n-end",     "type": "end",            "label": "End",             "position": {"x": 920, "y": 260}, "config": {}},
            ],
            "edges": [
                {"id": "e-1", "source": "n-start",  "source_handle": "output",   "target": "n-plan",   "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-2", "source": "n-plan",   "source_handle": "plan",     "target": "n-dev",    "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-3", "source": "n-dev",    "source_handle": "code",     "target": "n-review", "target_handle": "input", "label": "", "condition": ""},
                {"id": "e-4", "source": "n-review", "source_handle": "approved", "target": "n-end",    "target_handle": "input", "label": "", "condition": ""},
            ],
            "viewport": {"x": 0, "y": 0, "scale": 0.85},
            "groups": [], "sticky_notes": [],
        }),
    },
]


class WorkflowTemplateManager:

    async def seed_builtin_templates(self) -> None:
        async with get_connection() as db:
            for tpl in BUILTIN_TEMPLATES:
                existing = await (await db.execute(
                    "SELECT id FROM workflow_templates WHERE template_id=?",
                    (tpl["template_id"],),
                )).fetchone()
                if not existing:
                    await db.execute(
                        """INSERT INTO workflow_templates
                           (template_id, name, description, category, tags, graph_json, is_builtin)
                           VALUES (?,?,?,?,?,?,1)""",
                        (tpl["template_id"], tpl["name"], tpl["description"],
                         tpl["category"], json.dumps(tpl["tags"]), tpl["graph_json"]),
                    )
            await db.commit()
        logger.info(f"Seeded {len(BUILTIN_TEMPLATES)} built-in workflow templates")

    async def list_templates(self, category: str = "") -> list[dict]:
        async with get_connection() as db:
            if category:
                cur = await db.execute(
                    "SELECT template_id, name, description, category, tags, is_builtin, created_at "
                    "FROM workflow_templates WHERE category=? ORDER BY is_builtin DESC, name",
                    (category,),
                )
            else:
                cur = await db.execute(
                    "SELECT template_id, name, description, category, tags, is_builtin, created_at "
                    "FROM workflow_templates ORDER BY is_builtin DESC, name"
                )
            rows = await cur.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["tags"] = json.loads(d.get("tags", "[]"))
            except Exception:
                d["tags"] = []
            result.append(d)
        return result

    async def get_template(self, template_id: str) -> Optional[dict]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM workflow_templates WHERE template_id=?",
                (template_id,),
            )
            row = await cur.fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["graph"] = json.loads(d.get("graph_json", "{}"))
            d["tags"] = json.loads(d.get("tags", "[]"))
        except Exception:
            d["graph"] = {}
            d["tags"] = []
        return d

    async def create_template(
        self,
        name: str,
        description: str,
        category: str,
        graph_json: str,
        tags: list[str] | None = None,
        created_by: int = 0,
    ) -> str:
        template_id = f"tpl-{str(uuid.uuid4())[:8]}"
        async with get_connection() as db:
            await db.execute(
                """INSERT INTO workflow_templates
                   (template_id, name, description, category, tags, graph_json, is_builtin, created_by)
                   VALUES (?,?,?,?,?,?,0,?)""",
                (template_id, name, description, category,
                 json.dumps(tags or []), graph_json, created_by),
            )
            await db.commit()
        return template_id

    async def delete_template(self, template_id: str) -> bool:
        async with get_connection() as db:
            await db.execute(
                "DELETE FROM workflow_templates WHERE template_id=? AND is_builtin=0",
                (template_id,),
            )
            await db.commit()
        return True

    async def clone_to_workflow(self, template_id: str, new_name: str, user_id: int = 0) -> Optional[str]:
        """Create a new workflow from a template."""
        tpl = await self.get_template(template_id)
        if not tpl:
            return None
        from workflows.storage import workflow_storage
        from workflows.models import Workflow, WorkflowGraph
        import uuid as _uuid

        wf_id = f"wf-{str(_uuid.uuid4())[:8]}"
        try:
            graph = WorkflowGraph.model_validate(tpl.get("graph", {}))
        except Exception:
            graph = WorkflowGraph()

        wf = Workflow(
            workflow_id=wf_id,
            name=new_name or tpl["name"],
            description=tpl.get("description", ""),
            graph=graph,
        )
        await workflow_storage.save(wf, user_id)
        return wf_id

    async def export_template(self, template_id: str) -> Optional[dict]:
        return await self.get_template(template_id)

    async def import_template(self, data: dict, user_id: int = 0) -> str:
        return await self.create_template(
            name=data.get("name", "Imported Template"),
            description=data.get("description", ""),
            category=data.get("category", "general"),
            graph_json=json.dumps(data.get("graph", {})),
            tags=data.get("tags", []),
            created_by=user_id,
        )

    async def get_categories(self) -> list[str]:
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT DISTINCT category FROM workflow_templates ORDER BY category"
            )
            rows = await cur.fetchall()
        return [r["category"] for r in rows]


template_manager = WorkflowTemplateManager()
