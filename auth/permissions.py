"""Role-based permission checking."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

import yaml
from loguru import logger

from config import BASE_DIR


class PermissionManager:
    def __init__(self):
        self._config: dict = {}
        self._load()

    def _load(self) -> None:
        perm_file = BASE_DIR / "config" / "permissions.yaml"
        if perm_file.exists():
            with open(perm_file, encoding="utf-8") as f:
                self._config = yaml.safe_load(f) or {}
        else:
            logger.warning("permissions.yaml not found; using defaults.")

    def get_role_permissions(self, role: str) -> List[str]:
        roles = self._config.get("roles", {})
        role_data = roles.get(role, {})
        return role_data.get("permissions", [])

    def has_permission(self, role: str, permission: str) -> bool:
        perms = self.get_role_permissions(role)
        if "*" in perms:
            return True
        if permission in perms:
            return True
        # wildcard prefix check: "tools:filesystem" covers "tools:filesystem:read"
        for p in perms:
            if p.endswith("*") and permission.startswith(p[:-1]):
                return True
            if permission.startswith(p + ":"):
                return True
        return False

    def requires_approval(self, tool_name: str) -> bool:
        approved_tools = self._config.get("tools_requiring_approval", [])
        return tool_name in approved_tools

    def is_sensitive_operation(self, command: str) -> bool:
        sensitives = self._config.get("sensitive_operations", [])
        cmd_lower = command.lower()
        return any(s in cmd_lower for s in sensitives)

    def get_all_roles(self) -> List[str]:
        return list(self._config.get("roles", {}).keys())


permission_manager = PermissionManager()
