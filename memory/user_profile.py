"""L6 — User Profile Memory: private, structured per-user personal details.

Never shared, never exposed to other users.  Agents load this at the start
of every conversation to personalise tone, depth, and domain framing.

Auto-enrichment: after every agent turn, `auto_enrich()` is called to update
domain expertise and activity counters without any manual setup.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from loguru import logger
from database.init_db import get_connection

# Domain → trigger keywords (task text or agent_id substring).
# Order matters: first match wins for the "primary domain" label.
_DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "cae_engineering": [
        "ansa", "mesh", "pamcrash", "nastran", "lsdyna", "ls-dyna",
        "fea", "fem", "collision", "crash", "simulation", "abaqus",
        "element", "node", "pid", "shell", "solid", "property", "material",
        "import", "export", "pamcrash",
    ],
    "development": [
        "code", "script", "function", "python", "debug", "class",
        "module", "refactor", "unittest", "pytest",
    ],
    "research": [
        "research", "search", "find information", "look up",
        "summarize", "analyze", "compare", "survey",
    ],
    "documentation": [
        "document", "report", "write up", "describe", "explain",
        "create docs", "readme",
    ],
    "data_analysis": [
        "data", "table", "csv", "excel", "statistics",
        "chart", "plot", "dataframe", "pandas",
    ],
}


class UserProfileMemory:

    # ── CRUD ──────────────────────────────────────────────────────────────

    async def get(self, user_id: int) -> dict:
        """Return the user's profile dict; returns defaults if not yet created."""
        async with get_connection() as db:
            cur = await db.execute(
                "SELECT * FROM user_profiles WHERE user_id=?", (user_id,)
            )
            row = await cur.fetchone()
        if not row:
            return self._defaults(user_id)
        d = dict(row)
        d["domain_expertise"] = _jl(d.get("domain_expertise", "[]"), [])
        d["preferences"]      = _jl(d.get("preferences", "{}"), {})
        d["custom_fields"]    = _jl(d.get("custom_fields", "{}"), {})
        return d

    async def upsert(self, user_id: int, **fields: Any) -> None:
        """Create or update profile fields.  Pass keyword args for any subset of fields."""
        # Serialise JSON columns before writing
        for col in ("domain_expertise", "preferences", "custom_fields"):
            if col in fields and not isinstance(fields[col], str):
                fields[col] = json.dumps(fields[col])

        async with get_connection() as db:
            existing = await (await db.execute(
                "SELECT id FROM user_profiles WHERE user_id=?", (user_id,)
            )).fetchone()

            if existing:
                if not fields:
                    return
                set_clause = ", ".join(f"{k}=?" for k in fields)
                await db.execute(
                    f"UPDATE user_profiles SET {set_clause}, updated_at=datetime('now') "
                    f"WHERE user_id=?",
                    [*fields.values(), user_id],
                )
            else:
                cols   = ["user_id"] + list(fields.keys())
                pholds = ",".join("?" for _ in cols)
                await db.execute(
                    f"INSERT INTO user_profiles ({','.join(cols)}) VALUES ({pholds})",
                    [user_id, *fields.values()],
                )
            await db.commit()

    async def delete(self, user_id: int) -> None:
        async with get_connection() as db:
            await db.execute("DELETE FROM user_profiles WHERE user_id=?", (user_id,))
            await db.commit()

    async def get_with_user_info(self, user_id: int) -> dict:
        """Like get(), but auto-populates display_name from the users table on first load."""
        profile = await self.get(user_id)
        if not profile.get("display_name"):
            async with get_connection() as db:
                cur = await db.execute(
                    "SELECT username, email FROM users WHERE id=?", (user_id,)
                )
                row = await cur.fetchone()
            if row:
                name = row["username"] or (row["email"] or "").split("@")[0]
                if name:
                    await self.upsert(user_id, display_name=name)
                    profile["display_name"] = name
        return profile

    async def auto_enrich(
        self,
        user_id: int,
        agent_id: str = "",
        task: str = "",
        response: str = "",
        tool_results: list | None = None,
    ) -> None:
        """Observe one agent turn and update domain expertise + activity counters.

        Called automatically by MemoryService.save_agent_context after every turn.
        Updates are merged into the existing profile without overwriting manual edits.
        """
        profile = await self.get(user_id)
        custom  = dict(profile.get("custom_fields") or {})

        # ── Activity counters ─────────────────────────────────────────────
        custom["last_seen"]  = datetime.now(timezone.utc).isoformat()
        custom["task_count"] = custom.get("task_count", 0) + 1

        clean_agent = (
            agent_id.replace("_node", "").replace("_agent", "")
            if agent_id else "unknown"
        )
        agent_usage = custom.get("agent_usage") or {}
        if not isinstance(agent_usage, dict):
            agent_usage = {}
        agent_usage[clean_agent] = agent_usage.get(clean_agent, 0) + 1
        custom["agent_usage"]    = agent_usage
        custom["most_used_agent"] = max(agent_usage, key=lambda k: agent_usage[k])

        # ── Domain expertise inference ────────────────────────────────────
        task_lower  = task.lower()
        agent_lower = agent_id.lower()
        detected: list[str] = []
        for domain, keywords in _DOMAIN_KEYWORDS.items():
            if any(kw in task_lower or kw in agent_lower for kw in keywords):
                detected.append(domain)

        existing = list(profile.get("domain_expertise") or [])
        for d in detected:
            if d not in existing:
                existing.append(d)
        existing = existing[:10]  # cap at 10 entries

        await self.upsert(
            user_id,
            domain_expertise=existing,
            custom_fields=custom,
        )

    # ── Prompt helpers ─────────────────────────────────────────────────────

    def format_for_prompt(self, profile: dict) -> str:
        """Return a concise system-prompt prefix that personalises the agent.

        Only non-empty fields are included so the prompt stays short.
        Behavioral context (task count, most-used agent) is appended when available
        so the agent understands the user's experience level and primary domain.
        """
        lines: list[str] = []
        if profile.get("display_name"):
            lines.append(f"User name: {profile['display_name']}")
        if profile.get("role_title"):
            lines.append(f"Role: {profile['role_title']}")
        expertise = profile.get("domain_expertise") or []
        if expertise:
            lines.append(f"Domain expertise: {', '.join(expertise)}")
        style = profile.get("communication_style", "")
        if style and style != "professional":
            lines.append(f"Communication style preference: {style}")
        prefs = profile.get("preferences") or {}
        if prefs.get("response_language"):
            lines.append(f"Preferred response language: {prefs['response_language']}")
        if prefs.get("verbosity"):
            lines.append(f"Response verbosity: {prefs['verbosity']}")

        # Behavioral context from auto-enrichment (skip internal tracking keys)
        _skip = {"last_seen", "task_count", "agent_usage", "most_used_agent"}
        for k, v in (profile.get("custom_fields") or {}).items():
            if k not in _skip:
                lines.append(f"{k}: {v}")

        custom = profile.get("custom_fields") or {}
        if custom.get("most_used_agent"):
            lines.append(f"Primary agent used: {custom['most_used_agent']}")
        if custom.get("task_count"):
            lines.append(f"Tasks completed so far: {custom['task_count']}")

        if not lines:
            return ""
        return "USER CONTEXT:\n" + "\n".join(lines)

    # ── Internal ───────────────────────────────────────────────────────────

    @staticmethod
    def _defaults(user_id: int) -> dict:
        return {
            "user_id":            user_id,
            "display_name":       "",
            "role_title":         "",
            "domain_expertise":   [],
            "communication_style":"professional",
            "preferences":        {},
            "custom_fields":      {},
        }


def _jl(s: str, default: Any) -> Any:
    try:
        return json.loads(s)
    except Exception:
        return default


user_profile_memory = UserProfileMemory()
