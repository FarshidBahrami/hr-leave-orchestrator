# HR Leave Orchestrator

> A production-style multi-agent system that automates employee leave requests —
> from natural-language intake (formal or casual) through a deterministic, auditable
> policy engine, to human-in-the-loop manager approval delivered over Slack.

**Stack:** LangGraph · LangChain · Groq (`openai/gpt-oss-120b`) · Supabase (Postgres) ·
LangSmith · Slack Bolt (Socket Mode) · Docker · Railway

---

## What it does

An employee DMs the bot in plain language — *"need 3 days off next week, family thing"*
or *"Requesting annual leave from 12th to 15th Aug"* — and the system:

1. **Parses** the request into structured fields (leave type, dates, reason), asking a
   clarifying question if anything critical is missing
2. **Checks eligibility** against real policy data (leave balance, notice period,
   employment type) pulled live from Supabase
3. **Auto-decides** clear-cut cases (sufficient balance + notice met + policy permits it)
4. **Escalates ambiguous or high-stakes cases** to the employee's manager via a Slack
   DM with Approve/Reject buttons — the LangGraph execution genuinely pauses
   (`interrupt()`) and resumes only once the manager responds
5. **Writes the final decision back to Supabase**, including a human-readable audit
   trail explaining *why* the request was approved or rejected

Every run is traced end-to-end in LangSmith — node-by-node latency, token usage, and
cost are visible per request, not just the final output.

## Design decisions worth knowing about

- **Eligibility is rule-based, not LLM-decided.** The policy engine (balance, notice
  period, approval requirements) runs as deterministic code; the LLM is only used to
  *phrase* the explanation afterward. This keeps every decision auditable and
  reproducible — an HR system can't have "the LLM felt like it" as an answer to "why
  was this rejected."
- **Multi-turn state is thread-scoped, not global.** Each employee's conversation
  persists across clarification turns via a LangGraph checkpointer, then resets once a
  request is finalized — so a new, unrelated request doesn't inherit stale state from
  the last one.
- **Socket Mode over Events API** for the Slack integration — avoids needing a public
  webhook URL during local development. Noted trade-off: a larger production
  deployment would typically move to the HTTP Events API behind a load balancer.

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
  config/       # env var loading, settings (incl. regional LangSmith endpoint support)
  tools/        # Supabase read/write functions — the agent tool layer
  agents/       # LangGraph nodes: intake, fetch, eligibility, decision, finalize
  graph/        # LangGraph state schema + graph assembly (checkpointer, routing)
  slack/        # Slack Bolt app (Socket Mode) — employee DM + manager approval flow
scripts/
  link_slack_id.py   # one-time helper: links a Slack user ID to an employee record
tests/
schema.sql      # Supabase table definitions + seed data
Dockerfile      # containerized deployment target (Railway)
```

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
   - `SUPABASE_URL` / `SUPABASE_SECRET_KEY` — from your Supabase project's Settings → API Keys
   - `LANGCHAIN_API_KEY` — from smith.langchain.com (set `LANGCHAIN_ENDPOINT` too if your
     workspace is on a non-default region, e.g. APAC)
   - `SLACK_BOT_TOKEN` / `SLACK_APP_TOKEN` / `SLACK_SIGNING_SECRET` — from your Slack app
     config (Socket Mode enabled)

3. **Run the Supabase schema** (`schema.sql`) in your project's SQL Editor.

4. **Verify the DB connection**:
   ```bash
   uv run python tests/test_connection.py
   ```

5. **Run the full graph end-to-end** (auto-approve / auto-reject / clarification paths):
   ```bash
   uv run python tests/test_graph.py
   ```

6. **Link Slack identities** to your seeded employees (needed for the manager-approval
   flow to resolve who to notify):
   ```bash
   uv run python scripts/link_slack_id.py employee.one@example.com <slack_user_id>
   uv run python scripts/link_slack_id.py sara.manager@example.com <manager_slack_user_id>
   ```

7. **Run the Slack bot**:
   ```bash
   uv run python src/slack/bot.py
   ```

## Deployment

Containerized with Docker, deployed to **Railway**. Secrets are injected as
environment variables via Railway's dashboard — never committed to the repo. See
`Dockerfile` for the build; the bot runs as a long-lived process (Socket Mode
maintains an outbound websocket connection, so no exposed port is needed).

## Observability

Every graph run is traced in **LangSmith** — full node-by-node execution tree,
per-step latency, token usage, and cost. This is what makes debugging a multi-agent
system tractable in practice, and what makes the eligibility engine's decisions
independently verifiable after the fact.

## Known limitations (v1)

- In-memory thread/state tracking in the Slack bot — fine for a single-instance
  demo, but would need a persistent store (e.g. Postgres-backed checkpointer) to
  scale across multiple instances or survive a restart mid-conversation.
- No team-overlap / coverage-conflict checking (e.g. flagging that two people from
  the same team are already off on overlapping dates) — deferred to a phase 2.
- Row Level Security (RLS) is intentionally not enabled on the Supabase tables: all
  access goes through the server-side secret key, and there's no public-facing
  frontend consuming these tables directly. A multi-tenant production version would
  add RLS policies scoped by employee/team.

## Roadmap

- [ ] Team-overlap / coverage-conflict checks
- [ ] Persistent (Postgres-backed) LangGraph checkpointer for multi-instance scaling
- [ ] LangSmith eval dataset — regression-test the eligibility/extraction logic against
      a fixed set of edge cases whenever prompts change
- [ ] CI/CD: GitHub Actions auto-deploy to Railway on push to `main`