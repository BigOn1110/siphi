-- SIPHI database schema — Neon free Postgres (production).
-- Run: psql "$DATABASE_URL" -f data/schema.sql
-- Locally while building, the recorder uses SQLite (see siphi-core/recorder.py,
-- which creates equivalent tables). Keep the two in step: a column added here
-- must be added there too.
-- Never store real customer data in the repository. Backups live in
-- data/backups/ and are never committed (see .gitignore).

-- Customers: only businesses or people who have actually bought something.
-- A prospect becomes a customer only after a paid job.
CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    contact TEXT NOT NULL,              -- how to reach them (email or phone)
    kind TEXT NOT NULL DEFAULT 'business', -- business | freelancer | other
    notes TEXT NOT NULL DEFAULT '',
    first_paid_at TIMESTAMPTZ,          -- NULL until the first paid job
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Prospects: real businesses or people who might buy. No bought lead lists.
CREATE TABLE IF NOT EXISTS prospects (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    what_they_do TEXT NOT NULL DEFAULT '',
    contact TEXT NOT NULL,              -- how to reach them
    source TEXT NOT NULL DEFAULT 'manual', -- how they were found
    status TEXT NOT NULL DEFAULT 'new', -- new | contacted | replied | no | customer
    contacted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_prospects_status ON prospects (status);

-- Tasks: every unit of work, with full history.
-- A task with no row here did not happen.
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,                -- set by the orchestrator
    topic TEXT NOT NULL,
    customer TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'created',
    -- created | observed | analyzed | planned | proposed | executed
    -- | verified | verification_failed | recorded | reported | complete
    plan_json JSONB NOT NULL DEFAULT '{}',
    verification_json JSONB NOT NULL DEFAULT '{}',
    ai_requests_used INTEGER NOT NULL DEFAULT 0,
    provider_used TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks (status);
CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks (created_at);

-- Task history: one row per step of every task (the audit trail).
CREATE TABLE IF NOT EXISTS task_history (
    id SERIAL PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES tasks (id),
    step TEXT NOT NULL,                 -- OBSERVE, ANALYZE, PLAN, ...
    detail TEXT NOT NULL DEFAULT '',
    at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_history_task ON task_history (task_id);

-- Money: real costs and real revenue only. Projected numbers never go here.
CREATE TABLE IF NOT EXISTS money (
    id SERIAL PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('cost', 'revenue')),
    amount NUMERIC(12, 2) NOT NULL,
    currency TEXT NOT NULL DEFAULT 'MXN',
    description TEXT NOT NULL DEFAULT '',
    at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_money_kind ON money (kind);
