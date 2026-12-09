# SIPHI workflows

One workflow exists today. Add a new one only when a real customer needs it — the roadmap adds services after the first sale, not before.

## research-report.json — "Research a topic and draft a report"

**What it does:** takes a topic and a customer name, searches the web, fetches the source pages, drafts the report section by section, and returns a draft object with a source attached to every claim.

**Inputs:**

- `topic` (text) — what the customer asked to be researched.
- `customer` (text) — who the report is for.
- `length` (short / medium) — how long the report should be.

**Outputs:**

- A draft object: `{claims: [{text, sources}], links: [...]}` — the exact format `siphi-core/verifier.py` expects.

**Expected AI requests:** about 5–20 per report. Drafting runs on Gemini Flash-Lite (~500 requests/day free); final checks run on the main Flash model (~20/day free). If the workflow runs out of requests it must stop and report that — it must never silently shorten the report.

**Limits:**

- Gemini's daily request cap is the first wall: about 1–4 reports a day on the main model, more on Flash-Lite.
- A source that cannot be fetched is dropped, never quoted from its search snippet.
- If the material is thin, the draft must say what could not be found. It must not invent material.
- The draft is never sent to a customer from this workflow. Verification (`siphi-core/verifier.py`) and the founder's approval (Gate 2) happen first, in the orchestrator.

**Status:** skeleton. Import `research-report.json` into Activepieces Community Edition and complete each step's piece configuration there. The step names and order are fixed; the credentials and model settings live in `.env` on the server, never in this file.

**Note (9 Dec 2026):** the working prototype executes this workflow locally in Python (`siphi-core/orchestrator.py` + `research.py` + `drafter.py`), not through Activepieces. The Activepieces import is a later step, after the first live run and the first customer — importing it now would add a second execution path to maintain before the first one has earned anything.
