# SIPHI — System Architecture

Source: feasibility report, Section 3 (9 Dec 2026). Keep this file current: when a layer changes, update this document in the same commit.

## The idea in one paragraph

SIPHI is five layers and one gate. The gate is the point of the whole design: nothing leaves the building — no email to a customer, no payment, no public post — without a human saying yes.

## How the layers connect

1. **Business layer** (top): the service catalogue (what SIPHI sells), the price list, the prospect list, and the customer list. This is a set of records in the database, not code. It answers: what do we sell, to whom, for how much?
2. **Interface layer**: the dashboard. The founder sees pending tasks, approves or rejects them, sees customers and revenue, and reads the daily report. This is the only place a human touches the system day to day.
3. **Intelligence layer**: the orchestrator plus the model adapter. The orchestrator runs the nine-step cycle (observe, analyze, plan, propose, execute, verify, record, report, improve). The model adapter is the one place that talks to Gemini, OpenRouter, Groq, or a local model. Swap the model by changing the adapter's settings.
4. **Execution layer**: Activepieces workflows. Each workflow is one repeatable job: "research a topic and draft a report", "check a lead list and score it", "prepare a document". The orchestrator starts a workflow; the workflow calls the model, the web, email, or documents; the workflow returns a result.
5. **Data layer**: Neon Postgres. Four tables at the start: customers, prospects, tasks (with full history), and money (costs and revenue). Every action SIPHI takes writes a row before it reports success.

## The two gates and the kill switch

The human-approval gate sits between PROPOSE and EXECUTE, and again between EXECUTE and any external send. Two gates, not one:

- **Gate 1 — before work starts:** the orchestrator proposes a plan and its expected cost (in requests and time). The founder approves or rejects. No plan runs unapproved.
- **Gate 2 — before anything leaves:** the finished draft is shown to the founder. Only after approval does SIPHI send it to a customer, publish it, or spend money. Drafts are never sent automatically.

There is also a kill switch: one button on the dashboard that stops all workflows immediately.

## Diagram

```mermaid
flowchart TB
    subgraph Human["HUMAN — FOUNDER (YENEY)"]
        F["Founder\napproves, rejects,\nreviews, stops"]
    end

    subgraph Business["BUSINESS LAYER"]
        CAT["Service catalogue\n& price list"]
        CRM["Prospects & customers"]
        MONEY["Money ledger\ncosts & revenue"]
    end

    subgraph Interface["INTERFACE LAYER"]
        DASH["Dashboard\ntasks · approvals ·\ncustomers · daily report"]
        KILL["Kill switch\nstop all work"]
    end

    subgraph Intelligence["INTELLIGENCE LAYER"]
        ORC["Orchestrator\nOBSERVE → ANALYZE → PLAN\n→ PROPOSE → EXECUTE\n→ VERIFY → RECORD\n→ REPORT → IMPROVE"]
        ADAPT["Model adapter\nONE place that talks\nto the AI provider"]
    end

    subgraph Execution["EXECUTION LAYER"]
        AP["Activepieces CE\n(self-hosted)\nworkflows"]
        TOOLS["Tools\nweb search · email\n· documents · files"]
    end

    subgraph Data["DATA LAYER"]
        DB[("Neon Postgres\ncustomers · prospects\ntasks & history · money")]
    end

    subgraph Providers["AI PROVIDERS — SWAPPABLE"]
        GEM["Gemini API\nfree tier (primary)"]
        OR["OpenRouter :free\n(fallback)"]
        GROQ["Groq free\n(backup only)"]
        OLL["Ollama local\n(later)"]
    end

    subgraph Outside["OUTSIDE WORLD"]
        WEB["Web"]
        CUST["Customer"]
    end

    F --> DASH
    DASH --> CAT
    DASH --> CRM
    DASH --> MONEY
    DASH --> ORC
    KILL --> AP
    ORC --> ADAPT
    ADAPT --> GEM
    ADAPT --> OR
    ADAPT --> GROQ
    ADAPT --> OLL
    ORC -->|Gate 1: plan needs\nfounder approval| DASH
    DASH -->|approved| AP
    AP --> TOOLS
    TOOLS --> WEB
    AP -->|Gate 2: draft needs\nfounder approval| DASH
    DASH -->|approved to send| CUST
    ORC --> DB
    AP --> DB
    DASH --> DB
```

## What the diagram means in plain words

The founder is at the top. Nothing happens without her. The dashboard is the control room. The orchestrator is the worker that follows the nine-step cycle. The model adapter is the interchangeable plug — Gemini today, something else tomorrow. Activepieces does the repeatable jobs. The database remembers everything. And two gates — one before work, one before sending — make sure no machine acts alone on anything that matters.

## What this architecture is not

- It is not a chatbot. There is no public chat surface.
- It is not connected to a customer's inbox or calendar in the MVP.
- It does not spend money, sign agreements, or contact strangers on its own.
- It does not promise autonomy beyond one defined workflow at a time.
