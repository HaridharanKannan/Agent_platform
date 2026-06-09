"""Central tool registry with permission-aware dispatch."""

from __future__ import annotations

import inspect
from typing import Any, Callable, Optional
from dataclasses import dataclass, field

from loguru import logger
from auth.permissions import permission_manager


# Map Python annotation → JSON Schema type string
_TYPE_MAP = {
    str: "string", int: "integer", float: "number",
    bool: "boolean", list: "array", dict: "object",
}


@dataclass
class ToolDefinition:
    name: str
    description: str
    permission: str
    handler: Callable
    requires_approval: bool = False
    metadata: dict = field(default_factory=dict)

    def to_ollama_schema(self) -> dict:
        """Return an OpenAI-compatible function schema for Ollama tool calling."""
        sig = inspect.signature(self.handler)
        properties: dict = {}
        required: list[str] = []

        for pname, param in sig.parameters.items():
            ann = param.annotation
            json_type = _TYPE_MAP.get(ann, "string")
            # Optional[X] → unwrap to X
            if hasattr(ann, "__args__") and type(None) in ann.__args__:
                inner = [a for a in ann.__args__ if a is not type(None)]
                json_type = _TYPE_MAP.get(inner[0], "string") if inner else "string"

            properties[pname] = {
                "type": json_type,
                "description": self.metadata.get(f"param_{pname}", pname),
            }
            if param.default is inspect.Parameter.empty:
                required.append(pname)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        permission: str,
        handler: Callable,
        requires_approval: bool = False,
        metadata: Optional[dict] = None,
    ) -> None:
        self._tools[name] = ToolDefinition(
            name=name,
            description=description,
            permission=permission,
            handler=handler,
            requires_approval=requires_approval,
            metadata=metadata or {},
        )
        logger.debug(f"Tool registered: {name}")

    def get(self, name: str) -> Optional[ToolDefinition]:
        return self._tools.get(name)

    def list_tools(self, role: Optional[str] = None) -> list[dict]:
        result = []
        for t in self._tools.values():
            if role and not permission_manager.has_permission(role, t.permission):
                continue
            result.append({
                "name": t.name,
                "description": t.description,
                "permission": t.permission,
                "requires_approval": t.requires_approval,
            })
        return result

    def can_use(self, role: str, tool_name: str) -> bool:
        tool = self.get(tool_name)
        if not tool:
            return False
        return permission_manager.has_permission(role, tool.permission)

    def needs_approval(self, tool_name: str) -> bool:
        tool = self.get(tool_name)
        if not tool:
            return False
        return tool.requires_approval or permission_manager.requires_approval(tool.permission)

    async def execute(
        self,
        name: str,
        role: str,
        arguments: dict,
    ) -> dict:
        tool = self.get(name)
        if not tool:
            return {"error": f"Tool '{name}' not found.", "success": False}

        if not self.can_use(role, name):
            return {"error": f"Permission denied for tool '{name}'.", "success": False}

        try:
            result = await tool.handler(**arguments)
            return {"result": result, "success": True}
        except Exception as e:
            logger.error(f"Tool '{name}' execution error: {e}")
            return {"error": str(e), "success": False}


tool_registry = ToolRegistry()
