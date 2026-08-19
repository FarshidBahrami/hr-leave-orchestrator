# HR Leave Orchestrator

A multi-agent system that automates employee leave requests — parses natural-language
requests (formal or casual), checks eligibility against company policy, auto-decides
clear-cut cases, and escalates judgment calls to a manager via Slack.

Built with **LangGraph** (stateful orchestration + human-in-the-loop), **Groq**
(`llama-3.3-70b-versatile`) as the LLM, **Supabase** (Postgres) as the system of
record, and **LangSmith** for tracing/observability.

## Status

🚧 v1 in progress. Currently built: Supabase schema, DB tool layer.
Next: LangGraph state machine (intake → eligibility → auto-decide/escalate → write-back).

## Setup

1. **Clone and install dependencies** (using `uv`):
   ```bash
   uv sync
   ```

2. **Copy `.env.example` to `.env`** and fill in your credentials:
   ```bash
   cp .env.example .env
   ```
   You'll need:
   - `GROQ_API_KEY` — from console.groq.com
   - `SUPABASE_URL` and `SUPABASE_SECRET_KEY` — from your Supabase project's Settings → API Keys
   - `LANGCHAIN_API_KEY` — from smith.langchain.com (optional but recommended for tracing)
   - Slack tokens — added when we wire up the manager-approval step

3. **Run the Supabase schema** (`schema.sql`) in your project's SQL Editor if you haven't already.

4. **Verify the connection**:
   ```bash
   uv run python tests/test_connection.py
   ```
   This confirms your `.env` is correct and Supabase is reachable, before building
   the agent layer on top.

## Architecture

```
employee_message
    ▼
intake_parse (extract: leave_type, dates, reason)
    │
    ├──(missing info)──> ask_clarification ──> [wait for reply] ──> intake_parse
    │
    (complete)
    ▼
fetch_employee_data (Supabase: profile, balance, policy)
    ▼
eligibility_check
    ├──(policy violation / insufficient balance)──> auto_reject ──> write_db ──> respond
    ├──(clear-cut eligible)──> auto_approve ──> write_db ──> respond
    └──(ambiguous / requires approval)──> manager_approval [LangGraph interrupt]
                                                ├──approved──> write_db ──> respond
                                                └──rejected──> write_db ──> respond
```

## Project structure

```
src/
  config/       # env var loading, settings
  tools/        # Supabase read/write functions (agent tool layer)
  agents/       # LangGraph nodes and agent logic (WIP)
  graph/        # LangGraph state schema + graph assembly (WIP)
tests/
schema.sql      # Supabase table definitions + seed data
```

## Security note

Row Level Security (RLS) is intentionally not enabled on the Supabase tables:
all access goes through the server-side secret key (no public-facing frontend
consumes these tables directly). For a multi-tenant production version, RLS
policies scoped by employee/team would be the next step.
