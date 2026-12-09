# SIPHI — Decision Log

Every technical and business decision, with a date and a reason. When a free tier changes, a provider retires a model, or a choice turns out wrong, the response gets written here — not in a chat message that disappears.

## 2026-12-09 — First service is business research and reporting

- **Decision:** the first commercial service is (B) business research and reporting. Services (A) inquiry/lead management and (C) admin workflow automation wait.
- **Why:** it is the only candidate that fits the $0 budget, the free-tier limits, and a one-person team. It is batch work with no real-time promise, one report costs about 5–20 AI requests, and a prospect can judge a sample report before paying. Service A has the best long-term recurring revenue but needs always-on reliability the free tiers cannot promise, and no business hands its inbox to an unproven system.
- **Source:** feasibility report, Section 7.

## 2026-12-09 — Activepieces instead of n8n

- **Decision:** the workflow engine is Activepieces Community Edition (self-hosted), not n8n.
- **Why:** n8n Community Edition is under a Sustainable Use Licence that allows use "only for your own internal business purposes or for non-commercial or personal use". Hosting n8n as a service sold to clients is not covered — and selling workflow work to clients is SIPHI's whole business. Activepieces Community Edition is MIT-licensed: it can be used, changed, and sold on without asking permission. n8n is the better-known tool with the bigger community, but its licence forbids exactly what SIPHI plans to sell.
- **Source:** feasibility report, Sections 2.2 and 11.

## 2026-12-09 — Gemini free tier primary, OpenRouter :free fallback, one adapter

- **Decision:** Google Gemini API free tier is the primary model; OpenRouter `:free` models are the fallback; every model call goes through one adapter module (`siphi-core/model_adapter.py`).
- **Why:** Gemini is the only major provider with a permanent no-card free tier, and Flash-Lite allows about 500 requests a day — enough for a few reports daily. OpenRouter is the cheapest escape hatch from Gemini's daily cap (a one-time $10 credit purchase, only after revenue, raises its free cap from 50 to 1,000 requests a day). The adapter is the single most important technical decision: swapping providers must mean changing three settings, not rewriting workflows. Groq is backup only — its free tier drops to 100 requests a day on 14 Dec 2026. Ollama (local models) waits until a customer asks for private processing.
- **Known catch:** on the free tier, Google may use prompts and responses to improve its models. Never send a client's confidential information through the free tier. Clients must be told in writing how their data is handled.
- **Source:** feasibility report, Sections 2.1, 2.6, and 11.

## 2026-12-09 — Neon free Postgres, SQLite locally

- **Decision:** the database is Neon free Postgres in production; SQLite on the local machine while building.
- **Why:** Neon is the most generous free Postgres (1 GB storage, 100 compute-hours a month, no expiry, wakes itself). Render Free Postgres expires 30 days after creation, so it cannot hold customer records. Supabase Free pauses after a week of inactivity and gives less storage.
- **Source:** feasibility report, Section 2.3.

## 2026-12-09 — Oracle Cloud Always Free for hosting

- **Decision:** hosting is one Oracle Cloud Always Free Ampere A1 VM (2 OCPU, 12 GB RAM).
- **Why:** it is the only genuinely free always-on server found. Render Free spins down after 15 minutes without traffic; Railway is effectively $1 a month; Fly.io is a trial only. Oracle's catches: idle reclamation (keep real work running), tight capacity at sign-up, and terms already cut once (June 2026). The move plan is a $5–$12/month VPS.
- **Source:** feasibility report, Section 2.5.

## 2026-12-09 — Company name is TECEEF Corp

- **Decision:** the company is TECEEF Corp.
- **Why:** the founding brief spelled it TECCEF.CORP; the founder confirmed on 9 Dec 2026 that TECEEF is correct and TECCEF was a misspelling. Use TECEEF everywhere, including the repository, the dashboard, and any customer-facing material.
- **Source:** founder, 9 Dec 2026.

## 2026-12-09 — Dashboard built by the founder (FastAPI + plain HTML)

- **Decision:** the dashboard is a small FastAPI app with plain HTML templates, built by the founder, served from the same free server.
- **Why:** it is exactly hers, holds no customer data anywhere else, and has no licence or commercial-use restriction. Vercel Hobby is for non-commercial personal use only and would need Pro ($20/month) for a commercial product. The dashboard needs four screens and nothing more: task list, approval screen, customer and revenue list, daily report.
- **Source:** feasibility report, Sections 2.4 and 4.
