"""
Agent plugin loader.

Scans agents/plugins/*.py and registers any AgentDefinition objects
exported as a top-level  AGENT  or  AGENTS  variable.

Usage in a plugin file:
    # agents/plugins/my_agent.py
    from agents.agent_definition import AgentDefinition, ...

    AGENT = AgentDefinition(
        agent_id="my-agent",   # fixed ID keeps re-registrations idempotent
        name="My Agent",
        ...
    )

Or multiple agents:
    AGENTS = [AgentDefinition(...), AgentDefinition(...)]
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import List

from loguru import logger

from agents.agent_definition import AgentDefinition, save_agent_definition

PLUGINS_DIR = Path(__file__).parent / "plugins"


async def load_all_plugins(user_id: int = 1) -> int:
    """
    Discover and register every agent plugin found in agents/plugins/.
    Returns the number of agents registered.
    """
    PLUGINS_DIR.mkdir(exist_ok=True)

    # Ensure __init__.py exists so the folder is a package
    init_file = PLUGINS_DIR / "__init__.py"
    if not init_file.exists():
        init_file.write_text("")

    registered = 0
    for plugin_file in sorted(PLUGINS_DIR.glob("*.py")):
        if plugin_file.stem == "__init__":
            continue
        try:
            agents = _load_plugin(plugin_file)
            for defn in agents:
                await save_agent_definition(defn, user_id)
                logger.info(f"[plugin] Registered agent: {defn.name} ({defn.agent_id})")
                registered += 1
        except Exception as exc:
            logger.error(f"[plugin] Failed to load {plugin_file.name}: {exc}")

    if registered:
        logger.info(f"[plugin] {registered} agent(s) loaded from {PLUGINS_DIR}")
    return registered


def _load_plugin(path: Path) -> List[AgentDefinition]:
    """Import a plugin file and extract its AGENT / AGENTS exports."""
    module_name = f"agents.plugins.{path.stem}"

    # Load the file as a module without requiring it to be on sys.path
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot create module spec for {path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)              # type: ignore[union-attr]

    agents: List[AgentDefinition] = []

    # Support both  AGENT = AgentDefinition(...)  and  AGENTS = [...]
    if hasattr(module, "AGENTS"):
        raw = module.AGENTS
        agents = list(raw) if isinstance(raw, (list, tuple)) else [raw]
    elif hasattr(module, "AGENT"):
        agents = [module.AGENT]
    else:
        logger.warning(f"[plugin] {path.name} exports no AGENT or AGENTS variable — skipped")

    # Type-check
    for a in agents:
        if not isinstance(a, AgentDefinition):
            raise TypeError(f"Plugin {path.name}: expected AgentDefinition, got {type(a)}")

    return agents
