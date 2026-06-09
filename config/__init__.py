from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent.parent


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False
    title: str = "AI Agent Platform"


class DatabaseConfig(BaseModel):
    path: str = "storage/database.db"


class StorageConfig(BaseModel):
    documents: str = "storage/documents"
    workspaces: str = "storage/workspaces"
    vectors: str = "storage/vectors"
    chats: str = "storage/chats"
    audit: str = "storage/audit"
    models: str = "storage/models"


class AuthConfig(BaseModel):
    jwt_secret: str = "change-this-secret-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    api_key_prefix: str = "apk_"


class OllamaConfig(BaseModel):
    base_url: str = "http://localhost:11434"
    default_model: str = "llama3.2"
    timeout: int = 120


class ModelsConfig(BaseModel):
    coding: str = "deepseek-coder"
    research: str = "llama3.2"
    general: str = "llama3.2"
    document: str = "llama3.2"
    ansa: str = "qwen3:8b"  # needs native tool-calling support


class EmbeddingsConfig(BaseModel):
    model: str = "all-MiniLM-L6-v2"
    device: str = "cpu"
    local_models_dir: str = ""   # root folder for offline model directories
    offline_mode: bool = False   # block HuggingFace Hub network calls globally


class RAGConfig(BaseModel):
    chunk_size: int = 512
    chunk_overlap: int = 64
    top_k: int = 5
    collection_name: str = "agent_documents"


class MemoryConfig(BaseModel):
    max_short_term_messages: int = 20
    semantic_collection: str = "agent_memory"


class LoggingConfig(BaseModel):
    level: str = "INFO"
    file: str = "storage/audit/app.log"
    rotation: str = "10 MB"
    retention: str = "30 days"


class Settings(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    models: ModelsConfig = Field(default_factory=ModelsConfig)
    embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
    rag: RAGConfig = Field(default_factory=RAGConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @classmethod
    def load(cls) -> "Settings":
        config_file = BASE_DIR / "config" / "config.yaml"
        if config_file.exists():
            with open(config_file, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return cls.model_validate(data)
        return cls()

    def abs_path(self, relative: str) -> Path:
        return BASE_DIR / relative

    def db_path(self) -> Path:
        return self.abs_path(self.database.path)

    def storage_path(self, key: str) -> Path:
        val = getattr(self.storage, key, None)
        if val:
            return self.abs_path(val)
        raise ValueError(f"Unknown storage key: {key}")


settings = Settings.load()
