"""Routes tasks to the most appropriate local model."""

from __future__ import annotations

from typing import Optional

from config import settings


TASK_KEYWORDS = {
    "coding": [
        "code", "program", "script", "function", "class", "debug", "error",
        "implement", "algorithm", "python", "javascript", "sql", "api",
        "refactor", "test", "unit test", "fix bug",
    ],
    "research": [
        "research", "find", "search", "explain", "what is", "how does",
        "summarize", "analyze", "compare", "describe", "document",
        "retrieve", "knowledge",
    ],
    "document": [
        "document", "pdf", "file", "upload", "extract", "parse",
        "text", "content", "read file",
    ],
}


class ModelRouter:
    def __init__(self):
        self.models = settings.models

    def route(self, task: str, hint: Optional[str] = None) -> str:
        if hint:
            return self._model_for_type(hint)
        task_lower = task.lower()
        task_type = self._classify(task_lower)
        return self._model_for_type(task_type)

    def _classify(self, task: str) -> str:
        scores: dict[str, int] = {t: 0 for t in TASK_KEYWORDS}
        for task_type, keywords in TASK_KEYWORDS.items():
            for kw in keywords:
                if kw in task:
                    scores[task_type] += 1
        best = max(scores, key=lambda k: scores[k])
        return best if scores[best] > 0 else "research"

    def _model_for_type(self, task_type: str) -> str:
        mapping = {
            "coding": self.models.coding,
            "research": self.models.research,
            "document": self.models.document,
            "general": self.models.general,
            "ansa": self.models.ansa,
        }
        return mapping.get(task_type, self.models.general)

    def get_task_type(self, task: str) -> str:
        return self._classify(task.lower())


model_router = ModelRouter()
