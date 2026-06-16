"""SQLite database initialization and schema management."""

from __future__ import annotations

import aiosqlite
from contextlib import asynccontextmanager
from pathlib import Path
from loguru import logger

from config import settings


def get_db_path() -> Path:
    path = settings.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


SCHEMA_SQL = """
-- Users table
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    username    TEXT    UNIQUE NOT NULL,
    email       TEXT    UNIQUE NOT NULL,
    password_hash TEXT  NOT NULL,
    role        TEXT    NOT NULL DEFAULT 'viewer',
    api_key     TEXT    UNIQUE,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Sessions table
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT    UNIQUE NOT NULL,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    role        TEXT    NOT NULL,
    workspace   TEXT    NOT NULL,
    permissions TEXT    NOT NULL DEFAULT '[]',
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    expires_at  TEXT    NOT NULL,
    last_seen   TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Chat history table
CREATE TABLE IF NOT EXISTS chat_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id   TEXT    NOT NULL,
    session_id  TEXT    NOT NULL,
    user_id     INTEGER NOT NULL,
    role        TEXT    NOT NULL,
    content     TEXT    NOT NULL,
    metadata    TEXT    NOT NULL DEFAULT '{}',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Long-term memory table
CREATE TABLE IF NOT EXISTS memory (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    session_id  TEXT,
    key         TEXT    NOT NULL,
    value       TEXT    NOT NULL,
    memory_type TEXT    NOT NULL DEFAULT 'general',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, key)
);

-- Audit log table
CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now')),
    user_id     INTEGER,
    username    TEXT,
    session_id  TEXT,
    action_type TEXT    NOT NULL,
    action_data TEXT    NOT NULL DEFAULT '{}',
    result      TEXT    NOT NULL DEFAULT 'success',
    ip_address  TEXT,
    metadata    TEXT    NOT NULL DEFAULT '{}'
);

-- Approval requests table
CREATE TABLE IF NOT EXISTS approval_requests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      TEXT    UNIQUE NOT NULL,
    thread_id       TEXT    NOT NULL,
    session_id      TEXT    NOT NULL,
    user_id         INTEGER NOT NULL,
    action_type     TEXT    NOT NULL,
    action_data     TEXT    NOT NULL DEFAULT '{}',
    description     TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'pending',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    resolved_at     TEXT,
    resolver_id     INTEGER REFERENCES users(id),
    resolver_note   TEXT
);

-- Documents index table
CREATE TABLE IF NOT EXISTS documents (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id      TEXT    UNIQUE NOT NULL,
    filename    TEXT    NOT NULL,
    file_path   TEXT    NOT NULL,
    file_type   TEXT    NOT NULL,
    file_size   INTEGER NOT NULL DEFAULT 0,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    workspace   TEXT    NOT NULL DEFAULT 'default',
    indexed     INTEGER NOT NULL DEFAULT 0,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- MCP server registry
CREATE TABLE IF NOT EXISTS mcp_servers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    server_id       TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    transport       TEXT    NOT NULL DEFAULT 'http',
    url             TEXT,
    command         TEXT,
    args            TEXT    NOT NULL DEFAULT '[]',
    env             TEXT    NOT NULL DEFAULT '{}',
    headers         TEXT    NOT NULL DEFAULT '{}',
    -- Dedicated auth fields (convenience; also settable via headers JSON)
    user_id         TEXT    NOT NULL DEFAULT '',
    api_key         TEXT    NOT NULL DEFAULT '',
    is_active       INTEGER NOT NULL DEFAULT 1,
    tools_cache     TEXT    NOT NULL DEFAULT '[]',
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Custom agent definitions (v2 — includes all 6 building blocks)
CREATE TABLE IF NOT EXISTS agent_definitions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id        TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    -- ── Building block 1: Role-playing ──────────────────────────────
    role_playing    TEXT    NOT NULL DEFAULT '',
    -- ── Building block 2: Focus ──────────────────────────────────────
    focus           TEXT    NOT NULL DEFAULT '',
    focus_domain    TEXT    NOT NULL DEFAULT 'general',
    -- ── Building block 3: Tools (list of tool names) ─────────────────
    tools           TEXT    NOT NULL DEFAULT '[]',
    mcp_servers     TEXT    NOT NULL DEFAULT '[]',
    -- ── Building block 4: Cooperation ────────────────────────────────
    cooperation     TEXT    NOT NULL DEFAULT '{}',
    -- ── Building block 5: Guardrails ─────────────────────────────────
    guardrails      TEXT    NOT NULL DEFAULT '[]',
    -- ── Building block 6: Memory ─────────────────────────────────────
    memory_config   TEXT    NOT NULL DEFAULT '{}',
    -- ── Execution config ─────────────────────────────────────────────
    model           TEXT    NOT NULL DEFAULT '',
    system_prompt   TEXT    NOT NULL DEFAULT '',
    max_iterations  INTEGER NOT NULL DEFAULT 5,
    output_format   TEXT    NOT NULL DEFAULT '',
    temperature     REAL    NOT NULL DEFAULT 0.7,
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Visual workflows
CREATE TABLE IF NOT EXISTS workflows (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id     TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    graph_json      TEXT    NOT NULL DEFAULT '{"nodes":[],"edges":[]}',
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Workflow execution runs
CREATE TABLE IF NOT EXISTS workflow_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL,
    session_id      TEXT    NOT NULL,
    user_id         INTEGER NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'running',
    input_data      TEXT    NOT NULL DEFAULT '{}',
    output_data     TEXT    NOT NULL DEFAULT '{}',
    error           TEXT,
    started_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    completed_at    TEXT
);

-- ── Memory Center: L3 Semantic facts ────────────────────────────────
CREATE TABLE IF NOT EXISTS semantic_memories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_id   TEXT    UNIQUE NOT NULL,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    agent_id    TEXT    NOT NULL DEFAULT '',
    memory_type TEXT    NOT NULL DEFAULT 'fact',
    content     TEXT    NOT NULL,
    embedding_id TEXT   NOT NULL DEFAULT '',
    confidence  REAL    NOT NULL DEFAULT 1.0,
    source      TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'active',
    tags        TEXT    NOT NULL DEFAULT '[]',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    expires_at  TEXT
);

-- ── Memory Center: L4 Episodic memory ───────────────────────────────
CREATE TABLE IF NOT EXISTS episodic_memories (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id      TEXT    UNIQUE NOT NULL,
    user_id         INTEGER NOT NULL REFERENCES users(id),
    agent_id        TEXT    NOT NULL DEFAULT '',
    session_id      TEXT    NOT NULL DEFAULT '',
    task            TEXT    NOT NULL,
    context         TEXT    NOT NULL DEFAULT '{}',
    actions         TEXT    NOT NULL DEFAULT '[]',
    outcome         TEXT    NOT NULL DEFAULT '',
    outcome_quality TEXT    NOT NULL DEFAULT 'neutral',
    lessons         TEXT    NOT NULL DEFAULT '',
    embedding_id    TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Memory Center: Knowledge Bases ──────────────────────────────────
CREATE TABLE IF NOT EXISTS knowledge_bases (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    kb_id           TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    collection_name TEXT    UNIQUE NOT NULL,
    embedding_model TEXT    NOT NULL DEFAULT 'all-MiniLM-L6-v2',
    owner_id        INTEGER REFERENCES users(id),
    access_level    TEXT    NOT NULL DEFAULT 'private',
    document_count  INTEGER NOT NULL DEFAULT 0,
    chunk_count     INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── L6: User Profiles — private per-user personal details ───────────
CREATE TABLE IF NOT EXISTS user_profiles (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id              INTEGER UNIQUE NOT NULL REFERENCES users(id),
    display_name         TEXT    NOT NULL DEFAULT '',
    role_title           TEXT    NOT NULL DEFAULT '',
    domain_expertise     TEXT    NOT NULL DEFAULT '[]',   -- JSON array of domain strings
    communication_style  TEXT    NOT NULL DEFAULT 'professional',
    preferences          TEXT    NOT NULL DEFAULT '{}',   -- JSON: verbosity, language, etc.
    custom_fields        TEXT    NOT NULL DEFAULT '{}',   -- extensible JSON for any extra info
    updated_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── L7: Shared Task Pool — anonymous successful tasks from all users ──
CREATE TABLE IF NOT EXISTS shared_tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         TEXT    UNIQUE NOT NULL,
    agent_id        TEXT    NOT NULL DEFAULT '',
    domain          TEXT    NOT NULL DEFAULT 'general',
    task_description TEXT   NOT NULL,
    outcome_summary TEXT    NOT NULL DEFAULT '',
    tool_sequence   TEXT    NOT NULL DEFAULT '[]',  -- JSON: [{tool, args, result_summary}]
    quality_score   REAL    NOT NULL DEFAULT 0.0,   -- 0.0-1.0; only >=0.7 are stored
    tags            TEXT    NOT NULL DEFAULT '[]',  -- JSON array
    contributed_by  INTEGER REFERENCES users(id),   -- NULL when is_anonymous=1
    is_anonymous    INTEGER NOT NULL DEFAULT 1,
    usage_count     INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── L8: Domain Knowledge — agent-accumulated facts, shared across users
CREATE TABLE IF NOT EXISTS domain_knowledge (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    knowledge_id    TEXT    UNIQUE NOT NULL,
    agent_id        TEXT    NOT NULL DEFAULT '',    -- e.g. 'ansa_agent', 'researcher'
    domain          TEXT    NOT NULL DEFAULT 'general',
    category        TEXT    NOT NULL DEFAULT '',    -- 'api_pattern','error_fix','best_practice'
    title           TEXT    NOT NULL DEFAULT '',
    content         TEXT    NOT NULL,
    source_task_id  TEXT    NOT NULL DEFAULT '',    -- task_id that generated this
    confidence      REAL    NOT NULL DEFAULT 1.0,
    usage_count     INTEGER NOT NULL DEFAULT 0,
    last_used       TEXT,
    verified        INTEGER NOT NULL DEFAULT 0,     -- 1 = manually reviewed/confirmed
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Memory Center: Retention policies ───────────────────────────────
CREATE TABLE IF NOT EXISTS memory_policies (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_id       TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    memory_type     TEXT    NOT NULL,
    retention_days  INTEGER NOT NULL DEFAULT 90,
    max_items       INTEGER,
    auto_archive    INTEGER NOT NULL DEFAULT 0,
    auto_delete     INTEGER NOT NULL DEFAULT 0,
    classification  TEXT    NOT NULL DEFAULT 'internal',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Memory Center: Memory audit log ─────────────────────────────────
CREATE TABLE IF NOT EXISTS memory_audit (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp   TEXT    NOT NULL DEFAULT (datetime('now')),
    user_id     INTEGER,
    agent_id    TEXT    NOT NULL DEFAULT '',
    action      TEXT    NOT NULL,
    memory_type TEXT    NOT NULL,
    object_id   TEXT    NOT NULL DEFAULT '',
    details     TEXT    NOT NULL DEFAULT '{}'
);

-- ── RAG Studio: Pipelines ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_pipelines (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    pipeline_id         TEXT    UNIQUE NOT NULL,
    name                TEXT    NOT NULL,
    description         TEXT    NOT NULL DEFAULT '',
    chunking_strategy   TEXT    NOT NULL DEFAULT 'fixed',
    chunking_config     TEXT    NOT NULL DEFAULT '{"chunk_size":512,"chunk_overlap":64}',
    tokenizer           TEXT    NOT NULL DEFAULT 'whitespace',
    embedding_model     TEXT    NOT NULL DEFAULT 'all-MiniLM-L6-v2',
    embedding_provider  TEXT    NOT NULL DEFAULT 'local',
    embedding_config    TEXT    NOT NULL DEFAULT '{}',
    index_strategy      TEXT    NOT NULL DEFAULT 'dense',
    index_config        TEXT    NOT NULL DEFAULT '{}',
    retrieval_method    TEXT    NOT NULL DEFAULT 'similarity',
    retrieval_config    TEXT    NOT NULL DEFAULT '{"top_k":5}',
    reranker            TEXT    NOT NULL DEFAULT 'none',
    reranker_config     TEXT    NOT NULL DEFAULT '{}',
    metadata_config     TEXT    NOT NULL DEFAULT '{}',
    owner_id            INTEGER REFERENCES users(id),
    is_active           INTEGER NOT NULL DEFAULT 1,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Embedding Model Registry ────────────────────────────
CREATE TABLE IF NOT EXISTS rag_embedding_models (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id        TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    provider        TEXT    NOT NULL DEFAULT 'local',
    model_name      TEXT    NOT NULL,
    dimensions      INTEGER NOT NULL DEFAULT 384,
    max_tokens      INTEGER NOT NULL DEFAULT 512,
    is_enabled      INTEGER NOT NULL DEFAULT 1,
    config          TEXT    NOT NULL DEFAULT '{}',
    benchmark_data  TEXT    NOT NULL DEFAULT '{}',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Collections ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_collections (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id   TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    chroma_name     TEXT    UNIQUE NOT NULL,
    owner_id        INTEGER REFERENCES users(id),
    access_level    TEXT    NOT NULL DEFAULT 'private',
    document_count  INTEGER NOT NULL DEFAULT 0,
    chunk_count     INTEGER NOT NULL DEFAULT 0,
    total_tokens    INTEGER NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'active',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Collection Documents ────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_collection_docs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id          TEXT    UNIQUE NOT NULL,
    collection_id   TEXT    NOT NULL,
    filename        TEXT    NOT NULL,
    file_type       TEXT    NOT NULL DEFAULT '',
    file_size       INTEGER NOT NULL DEFAULT 0,
    chunk_count     INTEGER NOT NULL DEFAULT 0,
    token_count     INTEGER NOT NULL DEFAULT 0,
    doc_metadata    TEXT    NOT NULL DEFAULT '{}',
    status          TEXT    NOT NULL DEFAULT 'indexed',
    user_id         INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Doc Version History ─────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_doc_versions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id      TEXT    UNIQUE NOT NULL,
    collection_id   TEXT    NOT NULL,
    version_label   TEXT    NOT NULL DEFAULT '',
    docs_path       TEXT    NOT NULL DEFAULT '',
    pattern         TEXT    NOT NULL DEFAULT '*.html',
    file_count      INTEGER NOT NULL DEFAULT 0,
    chunk_count     INTEGER NOT NULL DEFAULT 0,
    notes           TEXT    NOT NULL DEFAULT '',
    is_current      INTEGER NOT NULL DEFAULT 0,
    indexed_by      INTEGER REFERENCES users(id),
    indexed_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_rag_doc_versions_coll ON rag_doc_versions(collection_id);

-- ── RAG Studio: Chunks (text stored for BM25) ───────────────────────
CREATE TABLE IF NOT EXISTS rag_chunks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    chunk_id        TEXT    UNIQUE NOT NULL,
    doc_id          TEXT    NOT NULL,
    collection_id   TEXT    NOT NULL,
    chunk_index     INTEGER NOT NULL DEFAULT 0,
    content         TEXT    NOT NULL DEFAULT '',
    content_hash    TEXT    NOT NULL DEFAULT '',
    token_count     INTEGER NOT NULL DEFAULT 0,
    chunk_metadata  TEXT    NOT NULL DEFAULT '{}',
    quality_score   REAL    NOT NULL DEFAULT 1.0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Query Log ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_query_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    query_id        TEXT    UNIQUE NOT NULL,
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    collection_id   TEXT    NOT NULL DEFAULT '',
    user_id         INTEGER,
    agent_id        TEXT    NOT NULL DEFAULT '',
    query           TEXT    NOT NULL,
    retrieval_method TEXT   NOT NULL DEFAULT '',
    top_k           INTEGER NOT NULL DEFAULT 5,
    results_count   INTEGER NOT NULL DEFAULT 0,
    latency_ms      INTEGER NOT NULL DEFAULT 0,
    reranked        INTEGER NOT NULL DEFAULT 0,
    tokens_used     INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Evaluation Datasets ─────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_eval_datasets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id      TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    collection_id   TEXT    NOT NULL DEFAULT '',
    owner_id        INTEGER REFERENCES users(id),
    question_count  INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Evaluation Questions ────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_eval_questions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id     TEXT    UNIQUE NOT NULL,
    dataset_id      TEXT    NOT NULL,
    question        TEXT    NOT NULL,
    expected_answer TEXT    NOT NULL DEFAULT '',
    reference_chunks TEXT   NOT NULL DEFAULT '[]',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Evaluation Results ──────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_eval_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id       TEXT    UNIQUE NOT NULL,
    dataset_id      TEXT    NOT NULL,
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    collection_id   TEXT    NOT NULL DEFAULT '',
    recall_at_k     REAL    NOT NULL DEFAULT 0,
    precision_at_k  REAL    NOT NULL DEFAULT 0,
    mrr             REAL    NOT NULL DEFAULT 0,
    ndcg            REAL    NOT NULL DEFAULT 0,
    hit_rate        REAL    NOT NULL DEFAULT 0,
    avg_latency_ms  REAL    NOT NULL DEFAULT 0,
    details         TEXT    NOT NULL DEFAULT '{}',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RAG Studio: Monitoring Metrics ──────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now')),
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    collection_id   TEXT    NOT NULL DEFAULT '',
    metric_name     TEXT    NOT NULL,
    metric_value    REAL    NOT NULL DEFAULT 0,
    dimensions      TEXT    NOT NULL DEFAULT '{}'
);

-- ── RAG Studio: Cost Events ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rag_cost_events (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id        TEXT    UNIQUE NOT NULL,
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now')),
    event_type      TEXT    NOT NULL,
    pipeline_id     TEXT    NOT NULL DEFAULT '',
    collection_id   TEXT    NOT NULL DEFAULT '',
    user_id         INTEGER,
    agent_id        TEXT    NOT NULL DEFAULT '',
    tokens          INTEGER NOT NULL DEFAULT 0,
    cost_usd        REAL    NOT NULL DEFAULT 0,
    model           TEXT    NOT NULL DEFAULT '',
    details         TEXT    NOT NULL DEFAULT '{}'
);

-- ── Enterprise Workflow Studio: Version history ──────────────────────
CREATE TABLE IF NOT EXISTS workflow_versions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id      TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL,
    version_number  INTEGER NOT NULL DEFAULT 1,
    graph_json      TEXT    NOT NULL DEFAULT '{"nodes":[],"edges":[]}',
    name            TEXT    NOT NULL DEFAULT '',
    description     TEXT    NOT NULL DEFAULT '',
    change_summary  TEXT    NOT NULL DEFAULT '',
    is_published    INTEGER NOT NULL DEFAULT 0,
    created_by      INTEGER,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Templates ────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_templates (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id     TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    category        TEXT    NOT NULL DEFAULT 'general',
    tags            TEXT    NOT NULL DEFAULT '[]',
    graph_json      TEXT    NOT NULL DEFAULT '{"nodes":[],"edges":[]}',
    is_builtin      INTEGER NOT NULL DEFAULT 0,
    created_by      INTEGER,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Variables ────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_variables (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    var_id          TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL DEFAULT '',
    name            TEXT    NOT NULL,
    var_type        TEXT    NOT NULL DEFAULT 'string',
    value           TEXT    NOT NULL DEFAULT '',
    scope           TEXT    NOT NULL DEFAULT 'workflow',
    description     TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Secrets ──────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_secrets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    secret_id       TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL DEFAULT '',
    name            TEXT    NOT NULL,
    secret_type     TEXT    NOT NULL DEFAULT 'api_key',
    encrypted_value TEXT    NOT NULL DEFAULT '',
    description     TEXT    NOT NULL DEFAULT '',
    created_by      INTEGER,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Schedules ────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_schedules (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id     TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL,
    name            TEXT    NOT NULL DEFAULT '',
    schedule_type   TEXT    NOT NULL DEFAULT 'cron',
    cron_expr       TEXT    NOT NULL DEFAULT '',
    input_data      TEXT    NOT NULL DEFAULT '{}',
    is_active       INTEGER NOT NULL DEFAULT 1,
    last_run        TEXT,
    next_run        TEXT,
    run_count       INTEGER NOT NULL DEFAULT 0,
    created_by      INTEGER,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Per-node execution logs ───────────────
CREATE TABLE IF NOT EXISTS workflow_node_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    log_id          TEXT    UNIQUE NOT NULL,
    run_id          TEXT    NOT NULL,
    node_id         TEXT    NOT NULL,
    node_type       TEXT    NOT NULL DEFAULT '',
    node_label      TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'running',
    input_snapshot  TEXT    NOT NULL DEFAULT '{}',
    output_data     TEXT    NOT NULL DEFAULT '',
    error_msg       TEXT    NOT NULL DEFAULT '',
    token_usage     INTEGER NOT NULL DEFAULT 0,
    latency_ms      INTEGER NOT NULL DEFAULT 0,
    started_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    completed_at    TEXT
);

-- ── Enterprise Workflow Studio: Aggregated metrics ───────────────────
CREATE TABLE IF NOT EXISTS workflow_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_id       TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL,
    run_id          TEXT    NOT NULL DEFAULT '',
    metric_name     TEXT    NOT NULL,
    metric_value    REAL    NOT NULL DEFAULT 0,
    dimensions      TEXT    NOT NULL DEFAULT '{}',
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Governance ───────────────────────────
CREATE TABLE IF NOT EXISTS workflow_governance (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id     TEXT    UNIQUE NOT NULL,
    owner           TEXT    NOT NULL DEFAULT '',
    category        TEXT    NOT NULL DEFAULT 'general',
    tags            TEXT    NOT NULL DEFAULT '[]',
    permissions     TEXT    NOT NULL DEFAULT '{}',
    compliance_tags TEXT    NOT NULL DEFAULT '[]',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Enterprise Workflow Studio: Audit log ────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_audit (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_id        TEXT    UNIQUE NOT NULL,
    workflow_id     TEXT    NOT NULL,
    action          TEXT    NOT NULL,
    user_id         INTEGER,
    username        TEXT    NOT NULL DEFAULT '',
    details         TEXT    NOT NULL DEFAULT '{}',
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ══════════════════════════════════════════════════════════════════════
-- Infrastructure Monitoring Subsystem
-- ══════════════════════════════════════════════════════════════════════

-- Raw hardware metric samples (pruned after 24 h; aggregated hourly)
CREATE TABLE IF NOT EXISTS infra_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp       TEXT    NOT NULL DEFAULT (datetime('now')),
    metric_type     TEXT    NOT NULL,
    metric_name     TEXT    NOT NULL,
    metric_value    REAL    NOT NULL DEFAULT 0,
    dimensions      TEXT    NOT NULL DEFAULT '{}'
);

-- Hourly aggregates (retained indefinitely)
CREATE TABLE IF NOT EXISTS infra_metrics_hourly (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    hour_bucket     TEXT    NOT NULL,
    metric_type     TEXT    NOT NULL,
    metric_name     TEXT    NOT NULL,
    avg_value       REAL    NOT NULL DEFAULT 0,
    min_value       REAL    NOT NULL DEFAULT 0,
    max_value       REAL    NOT NULL DEFAULT 0,
    sample_count    INTEGER NOT NULL DEFAULT 0,
    dimensions      TEXT    NOT NULL DEFAULT '{}',
    UNIQUE(hour_bucket, metric_type, metric_name, dimensions)
);

-- Agent execution metrics
CREATE TABLE IF NOT EXISTS agent_exec_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    execution_id    TEXT    UNIQUE NOT NULL,
    agent_name      TEXT    NOT NULL,
    session_id      TEXT    NOT NULL DEFAULT '',
    user_id         INTEGER NOT NULL DEFAULT 0,
    start_time      TEXT    NOT NULL DEFAULT (datetime('now')),
    end_time        TEXT,
    duration_ms     INTEGER NOT NULL DEFAULT 0,
    status          TEXT    NOT NULL DEFAULT 'running',
    tokens_input    INTEGER NOT NULL DEFAULT 0,
    tokens_output   INTEGER NOT NULL DEFAULT 0,
    tools_called    TEXT    NOT NULL DEFAULT '[]',
    memory_used_mb  REAL    NOT NULL DEFAULT 0,
    error_msg       TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- MCP tool execution metrics
CREATE TABLE IF NOT EXISTS mcp_exec_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    exec_id         TEXT    UNIQUE NOT NULL,
    mcp_server      TEXT    NOT NULL,
    tool_name       TEXT    NOT NULL,
    session_id      TEXT    NOT NULL DEFAULT '',
    user_id         INTEGER NOT NULL DEFAULT 0,
    execution_time_ms INTEGER NOT NULL DEFAULT 0,
    success         INTEGER NOT NULL DEFAULT 1,
    error_message   TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- LLM inference metrics
CREATE TABLE IF NOT EXISTS llm_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      TEXT    UNIQUE NOT NULL,
    model_name      TEXT    NOT NULL,
    provider        TEXT    NOT NULL DEFAULT 'ollama',
    prompt_tokens   INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    response_time_ms INTEGER NOT NULL DEFAULT 0,
    cost_usd        REAL    NOT NULL DEFAULT 0,
    success         INTEGER NOT NULL DEFAULT 1,
    session_id      TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Alert rules (configurable thresholds)
CREATE TABLE IF NOT EXISTS alert_rules (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id         TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    metric_type     TEXT    NOT NULL,
    metric_name     TEXT    NOT NULL,
    threshold       REAL    NOT NULL DEFAULT 0,
    operator        TEXT    NOT NULL DEFAULT 'gte',
    severity        TEXT    NOT NULL DEFAULT 'warning',
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Alert history
CREATE TABLE IF NOT EXISTS alert_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id        TEXT    UNIQUE NOT NULL,
    rule_id         TEXT    NOT NULL,
    rule_name       TEXT    NOT NULL DEFAULT '',
    metric_value    REAL    NOT NULL DEFAULT 0,
    threshold       REAL    NOT NULL DEFAULT 0,
    severity        TEXT    NOT NULL DEFAULT 'warning',
    message         TEXT    NOT NULL DEFAULT '',
    acknowledged    INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    acknowledged_at TEXT
);

-- ── RBAC: Dynamic Roles ─────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS roles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id     TEXT    UNIQUE NOT NULL,
    name        TEXT    UNIQUE NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    is_system   INTEGER NOT NULL DEFAULT 0,
    parent_role TEXT    NOT NULL DEFAULT '',
    org_id      INTEGER NOT NULL DEFAULT 1,
    color       TEXT    NOT NULL DEFAULT 'blue',
    created_by  INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── RBAC: Role Permission Catalog ────────────────────────────────────
CREATE TABLE IF NOT EXISTS role_permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id     TEXT    NOT NULL,
    permission  TEXT    NOT NULL,
    granted_by  INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(role_id, permission)
);

-- ── RBAC: User → Role Assignments ────────────────────────────────────
CREATE TABLE IF NOT EXISTS user_roles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    role_id     TEXT    NOT NULL,
    assigned_by INTEGER REFERENCES users(id),
    expires_at  TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, role_id)
);

-- ── API Key Management ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS api_keys (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    key_id      TEXT    UNIQUE NOT NULL,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    name        TEXT    NOT NULL,
    key_hash    TEXT    NOT NULL,
    key_prefix  TEXT    NOT NULL,
    scopes      TEXT    NOT NULL DEFAULT '["read"]',
    is_active   INTEGER NOT NULL DEFAULT 1,
    last_used   TEXT,
    usage_count INTEGER NOT NULL DEFAULT 0,
    expires_at  TEXT,
    rate_limit  INTEGER NOT NULL DEFAULT 1000,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    revoked_at  TEXT
);

-- ── Agent-Level Permissions ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS agent_permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    agent_id    TEXT    NOT NULL,
    can_view    INTEGER NOT NULL DEFAULT 0,
    can_execute INTEGER NOT NULL DEFAULT 0,
    can_edit    INTEGER NOT NULL DEFAULT 0,
    can_delete  INTEGER NOT NULL DEFAULT 0,
    can_share   INTEGER NOT NULL DEFAULT 0,
    can_export  INTEGER NOT NULL DEFAULT 0,
    granted_by  INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, agent_id)
);

-- ── Tool-Level Permissions ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS tool_permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    tool_name   TEXT    NOT NULL,
    can_view    INTEGER NOT NULL DEFAULT 0,
    can_execute INTEGER NOT NULL DEFAULT 0,
    is_admin    INTEGER NOT NULL DEFAULT 0,
    granted_by  INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, tool_name)
);

-- ── Workflow-Level Permissions ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS workflow_permissions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    workflow_id TEXT    NOT NULL,
    can_view    INTEGER NOT NULL DEFAULT 0,
    can_execute INTEGER NOT NULL DEFAULT 0,
    can_edit    INTEGER NOT NULL DEFAULT 0,
    can_delete  INTEGER NOT NULL DEFAULT 0,
    can_export  INTEGER NOT NULL DEFAULT 0,
    granted_by  INTEGER REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, workflow_id)
);

-- ── Resource Quotas ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS resource_quotas (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id                 INTEGER NOT NULL REFERENCES users(id) UNIQUE,
    max_concurrent_sessions INTEGER NOT NULL DEFAULT 3,
    max_agent_runs_daily    INTEGER NOT NULL DEFAULT 100,
    max_workflow_runs_daily INTEGER NOT NULL DEFAULT 50,
    max_tool_calls_daily    INTEGER NOT NULL DEFAULT 500,
    max_requests_daily      INTEGER NOT NULL DEFAULT 1000,
    max_requests_monthly    INTEGER NOT NULL DEFAULT 10000,
    max_token_usage_daily   INTEGER NOT NULL DEFAULT 100000,
    max_storage_mb          INTEGER NOT NULL DEFAULT 1024,
    current_daily_requests  INTEGER NOT NULL DEFAULT 0,
    current_daily_tokens    INTEGER NOT NULL DEFAULT 0,
    quota_reset_date        TEXT    NOT NULL DEFAULT (date('now')),
    created_at              TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at              TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Brute Force / Login Attempt Tracking ─────────────────────────────
CREATE TABLE IF NOT EXISTS login_attempts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    username     TEXT    NOT NULL,
    ip_address   TEXT    NOT NULL DEFAULT '',
    success      INTEGER NOT NULL DEFAULT 0,
    attempted_at TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ── Panel Visibility Control ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS panel_visibility (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id    TEXT    NOT NULL,
    panel_id   TEXT    NOT NULL,
    is_visible INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(role_id, panel_id)
);

<<<<<<< HEAD
-- ── Collection Access Control ─────────────────────────────────────────
-- Admin grants specific collections to agents and/or users.
-- target_type: 'agent' | 'user'
-- target_id:   agent_id string (e.g. 'researcher') or user_id integer as text
CREATE TABLE IF NOT EXISTS collection_access (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id   TEXT    NOT NULL,
    target_type     TEXT    NOT NULL,
    target_id       TEXT    NOT NULL,
    granted_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE(collection_id, target_type, target_id)
);

=======
>>>>>>> origin/main
-- ── Password History ──────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS password_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id),
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- ══════════════════════════════════════════════════════════════════════
-- Context & Memory Management Subsystem
-- ══════════════════════════════════════════════════════════════════════

-- Memory version store: raw + compacted conversation snapshots
CREATE TABLE IF NOT EXISTS memory_versions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id          TEXT    UNIQUE NOT NULL,
    parent_id           TEXT    NOT NULL DEFAULT '',
    session_id          TEXT    NOT NULL DEFAULT '',
    user_id             INTEGER NOT NULL DEFAULT 0,
    thread_id           TEXT    NOT NULL DEFAULT '',
    strategy            TEXT    NOT NULL DEFAULT 'raw',
    label               TEXT    NOT NULL DEFAULT '',
    source_messages     TEXT    NOT NULL DEFAULT '[]',
    compressed_text     TEXT    NOT NULL DEFAULT '',
    token_count_raw     INTEGER NOT NULL DEFAULT 0,
    token_count_compact INTEGER NOT NULL DEFAULT 0,
    compression_ratio   REAL    NOT NULL DEFAULT 1.0,
    message_count       INTEGER NOT NULL DEFAULT 0,
    is_active           INTEGER NOT NULL DEFAULT 1,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    created_by          INTEGER REFERENCES users(id)
);

-- Per-message importance scores for compression planning
CREATE TABLE IF NOT EXISTS memory_importance_scores (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    score_id            TEXT    UNIQUE NOT NULL,
    session_id          TEXT    NOT NULL DEFAULT '',
    user_id             INTEGER NOT NULL DEFAULT 0,
    message_hash        TEXT    NOT NULL DEFAULT '',
    role                TEXT    NOT NULL DEFAULT 'user',
    content_preview     TEXT    NOT NULL DEFAULT '',
    importance_score    REAL    NOT NULL DEFAULT 0.5,
    importance_level    TEXT    NOT NULL DEFAULT 'medium',
    compression_priority TEXT   NOT NULL DEFAULT 'medium',
    retention_policy    TEXT    NOT NULL DEFAULT 'standard',
    scored_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Periodic context window state captures
CREATE TABLE IF NOT EXISTS context_snapshots (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id          TEXT    UNIQUE NOT NULL,
    session_id           TEXT    NOT NULL DEFAULT '',
    user_id              INTEGER NOT NULL DEFAULT 0,
    model_name           TEXT    NOT NULL DEFAULT '',
    max_context_tokens   INTEGER NOT NULL DEFAULT 0,
    tokens_used          INTEGER NOT NULL DEFAULT 0,
    tokens_remaining     INTEGER NOT NULL DEFAULT 0,
    utilization_pct      REAL    NOT NULL DEFAULT 0.0,
    system_tokens        INTEGER NOT NULL DEFAULT 0,
    user_msg_tokens      INTEGER NOT NULL DEFAULT 0,
    assistant_msg_tokens INTEGER NOT NULL DEFAULT 0,
    tool_tokens          INTEGER NOT NULL DEFAULT 0,
    memory_tokens        INTEGER NOT NULL DEFAULT 0,
    rag_tokens           INTEGER NOT NULL DEFAULT 0,
    mcp_tokens           INTEGER NOT NULL DEFAULT 0,
    snapshot_data        TEXT    NOT NULL DEFAULT '{}',
    created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Compaction operation audit trail
CREATE TABLE IF NOT EXISTS compaction_audit (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_id    TEXT    UNIQUE NOT NULL,
    session_id  TEXT    NOT NULL DEFAULT '',
    user_id     INTEGER NOT NULL DEFAULT 0,
    action      TEXT    NOT NULL,
    version_id  TEXT    NOT NULL DEFAULT '',
    strategy    TEXT    NOT NULL DEFAULT '',
    details     TEXT    NOT NULL DEFAULT '{}',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

<<<<<<< HEAD
-- ── Agent Training System ────────────────────────────────────────────

-- Training sessions: grouping of training tasks
CREATE TABLE IF NOT EXISTS training_sessions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT    UNIQUE NOT NULL,
    agent_id        TEXT    NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'active',
    created_by      INTEGER REFERENCES users(id),
    total_tasks     INTEGER NOT NULL DEFAULT 0,
    completed_tasks INTEGER NOT NULL DEFAULT 0,
    approved_tasks  INTEGER NOT NULL DEFAULT 0,
    rejected_tasks  INTEGER NOT NULL DEFAULT 0,
    pending_tasks   INTEGER NOT NULL DEFAULT 0,
    accuracy_score  REAL    NOT NULL DEFAULT 0.0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Training tasks: individual response validation units
CREATE TABLE IF NOT EXISTS training_tasks (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id          TEXT    UNIQUE NOT NULL,
    session_id       TEXT    NOT NULL DEFAULT '',
    agent_id         TEXT    NOT NULL,
    user_input       TEXT    NOT NULL,
    context          TEXT    NOT NULL DEFAULT '{}',
    agent_response   TEXT    NOT NULL DEFAULT '',
    confidence_score REAL    NOT NULL DEFAULT 0.0,
    reasoning_trace  TEXT    NOT NULL DEFAULT '[]',
    sources_used     TEXT    NOT NULL DEFAULT '[]',
    tools_invoked    TEXT    NOT NULL DEFAULT '[]',
    status           TEXT    NOT NULL DEFAULT 'pending',
    reviewer_id      INTEGER REFERENCES users(id),
    reviewed_at      TEXT,
    model_version    TEXT    NOT NULL DEFAULT '',
    agent_version    TEXT    NOT NULL DEFAULT '',
    thread_id        TEXT    NOT NULL DEFAULT '',
    created_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Training feedback: immutable human review records
CREATE TABLE IF NOT EXISTS training_feedback (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_id      TEXT    UNIQUE NOT NULL,
    task_id          TEXT    NOT NULL,
    agent_id         TEXT    NOT NULL,
    session_id       TEXT    NOT NULL DEFAULT '',
    user_input       TEXT    NOT NULL,
    context          TEXT    NOT NULL DEFAULT '{}',
    agent_response   TEXT    NOT NULL,
    correct_response TEXT    NOT NULL DEFAULT '',
    reviewer_id      INTEGER NOT NULL REFERENCES users(id),
    reviewer_comments TEXT   NOT NULL DEFAULT '',
    decision         TEXT    NOT NULL,
    failure_category TEXT    NOT NULL DEFAULT '',
    confidence_score REAL    NOT NULL DEFAULT 0.0,
    timestamp        TEXT    NOT NULL DEFAULT (datetime('now')),
    agent_version    TEXT    NOT NULL DEFAULT '',
    model_version    TEXT    NOT NULL DEFAULT '',
    tool_usage       TEXT    NOT NULL DEFAULT '[]'
);

-- Learning records: patterns extracted from corrections
CREATE TABLE IF NOT EXISTS learning_records (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id         TEXT    UNIQUE NOT NULL,
    agent_id          TEXT    NOT NULL,
    feedback_id       TEXT    NOT NULL DEFAULT '',
    problem_pattern   TEXT    NOT NULL,
    expected_behavior TEXT    NOT NULL,
    correct_answer    TEXT    NOT NULL DEFAULT '',
    correction_reason TEXT    NOT NULL DEFAULT '',
    generalized_rule  TEXT    NOT NULL DEFAULT '',
    confidence_impact REAL    NOT NULL DEFAULT 0.0,
    validation_rules  TEXT    NOT NULL DEFAULT '[]',
    application_count INTEGER NOT NULL DEFAULT 0,
    is_active         INTEGER NOT NULL DEFAULT 1,
    created_at        TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Training knowledge repository
CREATE TABLE IF NOT EXISTS training_knowledge (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    knowledge_id     TEXT    UNIQUE NOT NULL,
    agent_id         TEXT    NOT NULL,
    knowledge_type   TEXT    NOT NULL DEFAULT 'correction',
    title            TEXT    NOT NULL,
    content          TEXT    NOT NULL,
    source_feedback_id TEXT  NOT NULL DEFAULT '',
    source_task_id   TEXT    NOT NULL DEFAULT '',
    tags             TEXT    NOT NULL DEFAULT '[]',
    is_active        INTEGER NOT NULL DEFAULT 1,
    usage_count      INTEGER NOT NULL DEFAULT 0,
    confidence       REAL    NOT NULL DEFAULT 1.0,
    created_by       INTEGER REFERENCES users(id),
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at       TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Versioned prompt overlays (additive layers, never touching foundation prompts)
CREATE TABLE IF NOT EXISTS prompt_overlays (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    overlay_id        TEXT    UNIQUE NOT NULL,
    agent_id          TEXT    NOT NULL,
    version           INTEGER NOT NULL DEFAULT 1,
    rules             TEXT    NOT NULL DEFAULT '[]',
    few_shot_examples TEXT    NOT NULL DEFAULT '[]',
    is_active         INTEGER NOT NULL DEFAULT 1,
    parent_version    INTEGER NOT NULL DEFAULT 0,
    created_from      TEXT    NOT NULL DEFAULT '',
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Evaluation datasets
CREATE TABLE IF NOT EXISTS eval_datasets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id      TEXT    UNIQUE NOT NULL,
    agent_id        TEXT    NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    total_questions INTEGER NOT NULL DEFAULT 0,
    created_by      INTEGER REFERENCES users(id),
    is_active       INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Evaluation questions
CREATE TABLE IF NOT EXISTS eval_questions (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id       TEXT    UNIQUE NOT NULL,
    dataset_id        TEXT    NOT NULL,
    agent_id          TEXT    NOT NULL,
    input             TEXT    NOT NULL,
    expected_output   TEXT    NOT NULL,
    scoring_criteria  TEXT    NOT NULL DEFAULT '{}',
    failure_type      TEXT    NOT NULL DEFAULT '',
    difficulty_level  TEXT    NOT NULL DEFAULT 'medium',
    source_task_id    TEXT    NOT NULL DEFAULT '',
    source_feedback_id TEXT   NOT NULL DEFAULT '',
    is_active         INTEGER NOT NULL DEFAULT 1,
    created_at        TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Evaluation benchmark run results
CREATE TABLE IF NOT EXISTS eval_results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id       TEXT    UNIQUE NOT NULL,
    dataset_id      TEXT    NOT NULL,
    agent_id        TEXT    NOT NULL,
    agent_version   TEXT    NOT NULL DEFAULT '',
    run_by          INTEGER REFERENCES users(id),
    total_questions INTEGER NOT NULL DEFAULT 0,
    passed          INTEGER NOT NULL DEFAULT 0,
    failed          INTEGER NOT NULL DEFAULT 0,
    accuracy_score  REAL    NOT NULL DEFAULT 0.0,
    run_details     TEXT    NOT NULL DEFAULT '[]',
    run_at          TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Agent training version snapshots
CREATE TABLE IF NOT EXISTS agent_training_versions (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id           TEXT    UNIQUE NOT NULL,
    agent_id             TEXT    NOT NULL,
    version_number       INTEGER NOT NULL DEFAULT 1,
    prompt_version       INTEGER NOT NULL DEFAULT 0,
    knowledge_snapshot   TEXT    NOT NULL DEFAULT '{}',
    eval_score           REAL    NOT NULL DEFAULT 0.0,
    approval_rate        REAL    NOT NULL DEFAULT 0.0,
    knowledge_coverage   REAL    NOT NULL DEFAULT 0.0,
    tool_reliability     REAL    NOT NULL DEFAULT 0.0,
    regression_score     REAL    NOT NULL DEFAULT 0.0,
    deployment_readiness TEXT    NOT NULL DEFAULT 'Not Ready',
    is_deployed          INTEGER NOT NULL DEFAULT 0,
    deployment_notes     TEXT    NOT NULL DEFAULT '',
    created_by           INTEGER REFERENCES users(id),
    created_at           TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Deployment approval workflow
CREATE TABLE IF NOT EXISTS deployment_approvals (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    approval_id      TEXT    UNIQUE NOT NULL,
    agent_id         TEXT    NOT NULL,
    version_id       TEXT    NOT NULL,
    requested_by     INTEGER REFERENCES users(id),
    target_env       TEXT    NOT NULL DEFAULT 'pilot',
    deployment_score REAL    NOT NULL DEFAULT 0.0,
    benchmark_results TEXT   NOT NULL DEFAULT '{}',
    status           TEXT    NOT NULL DEFAULT 'pending',
    reviewer_id      INTEGER REFERENCES users(id),
    reviewer_notes   TEXT    NOT NULL DEFAULT '',
    requested_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    reviewed_at      TEXT
);

-- ══════════════════════════════════════════════════════════════════════
-- Unified Dynamic Tool Discovery & Permission Framework
-- ══════════════════════════════════════════════════════════════════════

-- Unified Tool Catalog: every executable capability registered here
CREATE TABLE IF NOT EXISTS unified_tool_catalog (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_id         TEXT    UNIQUE NOT NULL,
    name            TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    tool_type       TEXT    NOT NULL DEFAULT 'PLATFORM',
    category        TEXT    NOT NULL DEFAULT 'GENERAL',
    source          TEXT    NOT NULL DEFAULT '',
    owner           TEXT    NOT NULL DEFAULT 'system',
    version         TEXT    NOT NULL DEFAULT '1.0.0',
    required_permission TEXT NOT NULL DEFAULT 'tools:use',
    input_schema    TEXT    NOT NULL DEFAULT '{}',
    allowed_roles   TEXT    NOT NULL DEFAULT '[]',
    allowed_agents  TEXT    NOT NULL DEFAULT '[]',
    allowed_projects TEXT   NOT NULL DEFAULT '[]',
    allowed_departments TEXT NOT NULL DEFAULT '[]',
    is_enabled      INTEGER NOT NULL DEFAULT 1,
    requires_approval INTEGER NOT NULL DEFAULT 0,
    environment     TEXT    NOT NULL DEFAULT 'all',
    tags            TEXT    NOT NULL DEFAULT '[]',
    metadata        TEXT    NOT NULL DEFAULT '{}',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Tool Access Policies: fine-grained allow/deny rules per entity
CREATE TABLE IF NOT EXISTS tool_access_policies (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    policy_id       TEXT    UNIQUE NOT NULL,
    tool_id         TEXT    NOT NULL,
    entity_type     TEXT    NOT NULL,
    entity_value    TEXT    NOT NULL,
    access          TEXT    NOT NULL DEFAULT 'allow',
    granted_by      INTEGER REFERENCES users(id),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Tool Health Metrics: per-tool availability and performance
CREATE TABLE IF NOT EXISTS tool_health_metrics (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_id         TEXT    UNIQUE NOT NULL,
    health_status   TEXT    NOT NULL DEFAULT 'unknown',
    total_calls     INTEGER NOT NULL DEFAULT 0,
    success_count   INTEGER NOT NULL DEFAULT 0,
    error_count     INTEGER NOT NULL DEFAULT 0,
    timeout_count   INTEGER NOT NULL DEFAULT 0,
    avg_latency_ms  REAL    NOT NULL DEFAULT 0.0,
    last_latency_ms REAL    NOT NULL DEFAULT 0.0,
    p95_latency_ms  REAL    NOT NULL DEFAULT 0.0,
    success_rate    REAL    NOT NULL DEFAULT 1.0,
    last_checked    TEXT,
    last_error      TEXT    NOT NULL DEFAULT '',
    last_used       TEXT,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Tool Discovery Cache: TTL-based cached discovery results
CREATE TABLE IF NOT EXISTS tool_discovery_cache (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_key       TEXT    UNIQUE NOT NULL,
    tool_ids        TEXT    NOT NULL DEFAULT '[]',
    context_hash    TEXT    NOT NULL DEFAULT '',
    expires_at      TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tool_catalog_type ON unified_tool_catalog(tool_type);
CREATE INDEX IF NOT EXISTS idx_tool_catalog_cat ON unified_tool_catalog(category);
CREATE INDEX IF NOT EXISTS idx_tool_catalog_enabled ON unified_tool_catalog(is_enabled);
CREATE INDEX IF NOT EXISTS idx_tool_policies_tool ON tool_access_policies(tool_id);
CREATE INDEX IF NOT EXISTS idx_tool_policies_entity ON tool_access_policies(entity_type, entity_value);
CREATE INDEX IF NOT EXISTS idx_tool_health_status ON tool_health_metrics(health_status);

=======
>>>>>>> origin/main
-- Indexes
CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_thread ON chat_history(thread_id);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_memory_user ON memory(user_id);
CREATE INDEX IF NOT EXISTS idx_approval_status ON approval_requests(status);
CREATE INDEX IF NOT EXISTS idx_documents_user ON documents(user_id);
CREATE INDEX IF NOT EXISTS idx_workflows_user ON workflows(created_by);
CREATE INDEX IF NOT EXISTS idx_workflow_runs ON workflow_runs(workflow_id);
CREATE INDEX IF NOT EXISTS idx_sem_mem_user ON semantic_memories(user_id);
CREATE INDEX IF NOT EXISTS idx_sem_mem_type ON semantic_memories(memory_type);
CREATE INDEX IF NOT EXISTS idx_ep_mem_user ON episodic_memories(user_id);
CREATE INDEX IF NOT EXISTS idx_kb_owner ON knowledge_bases(owner_id);
CREATE INDEX IF NOT EXISTS idx_mem_audit_time ON memory_audit(timestamp);
CREATE INDEX IF NOT EXISTS idx_wf_versions ON workflow_versions(workflow_id);
CREATE INDEX IF NOT EXISTS idx_wf_templates_cat ON workflow_templates(category);
CREATE INDEX IF NOT EXISTS idx_wf_variables ON workflow_variables(workflow_id);
CREATE INDEX IF NOT EXISTS idx_wf_schedules ON workflow_schedules(workflow_id);
CREATE INDEX IF NOT EXISTS idx_wf_node_logs ON workflow_node_logs(run_id);
CREATE INDEX IF NOT EXISTS idx_wf_metrics ON workflow_metrics(workflow_id);
CREATE INDEX IF NOT EXISTS idx_wf_audit ON workflow_audit(workflow_id);
CREATE INDEX IF NOT EXISTS idx_api_keys_user ON api_keys(user_id);
CREATE INDEX IF NOT EXISTS idx_agent_perms ON agent_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_tool_perms ON tool_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_wf_perms ON workflow_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_login_attempts ON login_attempts(username, attempted_at);
CREATE INDEX IF NOT EXISTS idx_roles ON roles(org_id);

-- Monitoring indexes
CREATE INDEX IF NOT EXISTS idx_infra_ts ON infra_metrics(timestamp);
CREATE INDEX IF NOT EXISTS idx_infra_type ON infra_metrics(metric_type, metric_name);
CREATE INDEX IF NOT EXISTS idx_infra_hourly ON infra_metrics_hourly(hour_bucket, metric_type);
CREATE INDEX IF NOT EXISTS idx_agent_exec_ts ON agent_exec_metrics(created_at);
CREATE INDEX IF NOT EXISTS idx_agent_exec_name ON agent_exec_metrics(agent_name);
CREATE INDEX IF NOT EXISTS idx_mcp_exec_ts ON mcp_exec_metrics(created_at);
CREATE INDEX IF NOT EXISTS idx_mcp_exec_tool ON mcp_exec_metrics(tool_name, mcp_server);
CREATE INDEX IF NOT EXISTS idx_llm_ts ON llm_metrics(created_at);
CREATE INDEX IF NOT EXISTS idx_llm_model ON llm_metrics(model_name);
CREATE INDEX IF NOT EXISTS idx_alert_history ON alert_history(created_at, acknowledged);
<<<<<<< HEAD

-- Budget Mode: per-user configuration
CREATE TABLE IF NOT EXISTS budget_mode_config (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL UNIQUE,
    config_json TEXT    NOT NULL DEFAULT '{}',
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Budget Mode: per-call token savings metrics
CREATE TABLE IF NOT EXISTS budget_metrics (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id     TEXT    NOT NULL,
    user_id        INTEGER NOT NULL,
    agent_name     TEXT    NOT NULL DEFAULT '',
    budget_mode    TEXT    NOT NULL DEFAULT 'OFF',
    tokens_before  INTEGER NOT NULL DEFAULT 0,
    tokens_after   INTEGER NOT NULL DEFAULT 0,
    memory_saved   INTEGER NOT NULL DEFAULT 0,
    tool_saved     INTEGER NOT NULL DEFAULT 0,
    rag_saved      INTEGER NOT NULL DEFAULT 0,
    context_saved  INTEGER NOT NULL DEFAULT 0,
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_budget_config_user  ON budget_mode_config(user_id);
CREATE INDEX IF NOT EXISTS idx_budget_metrics_user ON budget_metrics(user_id, created_at);
=======
>>>>>>> origin/main
"""


async def init_database() -> None:
    db_path = get_db_path()
    logger.info(f"Initializing database at {db_path}")

    async with aiosqlite.connect(str(db_path)) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()

    # Non-destructive migrations: add new columns to existing tables
    await _run_migrations(db_path)

    logger.info("Database schema ready.")


# Columns added after v1 — each migration is idempotent (ALTER TABLE is skipped
# silently if the column already exists).
_MIGRATIONS = [
    ("agent_definitions", "role_playing",   "TEXT NOT NULL DEFAULT ''"),
    ("agent_definitions", "focus",          "TEXT NOT NULL DEFAULT ''"),
    ("agent_definitions", "focus_domain",   "TEXT NOT NULL DEFAULT 'general'"),
    ("agent_definitions", "cooperation",    "TEXT NOT NULL DEFAULT '{}'"),
    ("agent_definitions", "guardrails",     "TEXT NOT NULL DEFAULT '[]'"),
    ("agent_definitions", "memory_config",  "TEXT NOT NULL DEFAULT '{}'"),
    ("agent_definitions", "max_iterations", "INTEGER NOT NULL DEFAULT 5"),
    ("agent_definitions", "output_format",  "TEXT NOT NULL DEFAULT ''"),
    ("agent_definitions", "temperature",    "REAL NOT NULL DEFAULT 0.7"),
    ("agent_definitions", "mcp_servers",    "TEXT NOT NULL DEFAULT '[]'"),
    # mcp_servers auth fields (added in v3)
    ("mcp_servers",       "user_id",        "TEXT NOT NULL DEFAULT ''"),
    ("mcp_servers",       "api_key",        "TEXT NOT NULL DEFAULT ''"),
    # per-user MCP credentials (added in v4)
    ("users",             "mcp_api_key",    "TEXT NOT NULL DEFAULT ''"),
    # per-user external service user ID assigned by admin (added in v5)
    ("users",             "external_user_id", "TEXT NOT NULL DEFAULT ''"),
    # Memory Center columns (v6)
    ("documents",         "kb_id",            "TEXT NOT NULL DEFAULT ''"),
    # RAG Studio columns (v7)
    ("rag_collections",   "total_tokens",     "INTEGER NOT NULL DEFAULT 0"),
    ("rag_collection_docs","token_count",      "INTEGER NOT NULL DEFAULT 0"),
    # Enterprise Workflow Studio columns (v8)
    ("workflows",         "status",           "TEXT NOT NULL DEFAULT 'draft'"),
    ("workflows",         "current_version",  "INTEGER NOT NULL DEFAULT 1"),
    ("workflows",         "tags",             "TEXT NOT NULL DEFAULT '[]'"),
    ("workflows",         "category",         "TEXT NOT NULL DEFAULT 'general'"),
    ("workflow_runs",     "duration_ms",      "INTEGER NOT NULL DEFAULT 0"),
    ("workflow_runs",     "node_count",       "INTEGER NOT NULL DEFAULT 0"),
    # RBAC v9: extended user profile fields
    ("users",    "full_name",       "TEXT NOT NULL DEFAULT ''"),
    ("users",    "department",      "TEXT NOT NULL DEFAULT ''"),
    ("users",    "designation",     "TEXT NOT NULL DEFAULT ''"),
    ("users",    "expiry_date",     "TEXT"),
    ("users",    "failed_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ("users",    "locked_until",    "TEXT"),
    ("users",    "last_login",      "TEXT"),
    ("users",    "last_ip",         "TEXT NOT NULL DEFAULT ''"),
    ("users",    "org_id",          "INTEGER NOT NULL DEFAULT 1"),
    # RBAC v9: session metadata
    ("sessions", "ip_address",      "TEXT NOT NULL DEFAULT ''"),
    ("sessions", "user_agent",      "TEXT NOT NULL DEFAULT ''"),
    ("sessions", "device_id",       "TEXT NOT NULL DEFAULT ''"),
    # RBAC v9: enriched audit log
    ("audit_log", "resource_type",  "TEXT NOT NULL DEFAULT ''"),
    ("audit_log", "resource_id",    "TEXT NOT NULL DEFAULT ''"),
    ("audit_log", "before_value",   "TEXT NOT NULL DEFAULT ''"),
    ("audit_log", "after_value",    "TEXT NOT NULL DEFAULT ''"),
    # RAG v10: record actual model+prefix used at index time, independent of pipeline
    ("rag_collections", "index_embedding_model",    "TEXT NOT NULL DEFAULT ''"),
    ("rag_collections", "index_embedding_provider",  "TEXT NOT NULL DEFAULT ''"),
    ("rag_collections", "index_task_prefix",          "TEXT NOT NULL DEFAULT ''"),
    # RAG v11: record the retrieval method that produced correct results for this
    # collection, so any caller (agent, UI, API) uses the right strategy automatically.
    ("rag_collections", "preferred_retrieval_method", "TEXT NOT NULL DEFAULT ''"),
    # Context & Memory Management v12
    ("memory_versions", "is_active",           "INTEGER NOT NULL DEFAULT 1"),
    ("memory_importance_scores", "retention_policy", "TEXT NOT NULL DEFAULT 'standard'"),
    ("context_snapshots", "mcp_tokens",        "INTEGER NOT NULL DEFAULT 0"),
<<<<<<< HEAD
    # Agent Training v13
    ("training_tasks",    "context",           "TEXT NOT NULL DEFAULT '{}'"),
    ("training_feedback", "context",           "TEXT NOT NULL DEFAULT '{}'"),
    # Unified Tool Discovery v14: agent-level tool category filtering
    ("agent_definitions", "allowed_tool_categories", "TEXT NOT NULL DEFAULT '[]'"),
    ("agent_definitions", "blocked_tool_categories", "TEXT NOT NULL DEFAULT '[]'"),
    ("agent_definitions", "allowed_tools",     "TEXT NOT NULL DEFAULT '[]'"),
    ("agent_definitions", "blocked_tools",     "TEXT NOT NULL DEFAULT '[]'"),
    ("agent_definitions", "max_tools_per_req", "INTEGER NOT NULL DEFAULT 20"),
    # MCP per-agent identity v15: X-Agent-ID header for per-agent tool whitelisting
    ("agent_definitions", "mcp_agent_id",      "TEXT NOT NULL DEFAULT ''"),
=======
>>>>>>> origin/main
]


async def _run_migrations(db_path) -> None:
    async with aiosqlite.connect(str(db_path)) as db:
        db.row_factory = aiosqlite.Row
        for table, column, col_def in _MIGRATIONS:
            try:
                await db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")
                logger.info(f"Migration: added {table}.{column}")
            except Exception:
                pass  # Column already exists — skip silently
        await db.commit()


@asynccontextmanager
async def get_connection():
    """Async context manager: yields a configured aiosqlite connection."""
    db_path = get_db_path()
    async with aiosqlite.connect(str(db_path)) as conn:
        conn.row_factory = aiosqlite.Row
        await conn.execute("PRAGMA journal_mode=WAL")
        await conn.execute("PRAGMA foreign_keys=ON")
        yield conn
