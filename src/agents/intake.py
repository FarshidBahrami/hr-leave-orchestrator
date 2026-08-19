"""
Intake node: parses the employee's free-text message into a structured
leave request. Handles both formal ("Requesting annual leave from 12th
to 15th Aug") and casual ("need 3 days off next week, family thing")
phrasing. Flags missing fields rather than guessing at them.
"""

import json
from datetime import date
from src.agents.llm import get_llm
from src.graph.state import LeaveRequestState

REQUIRED_FIELDS = ["leave_type", "start_date", "end_date", "reason"]

EXTRACTION_PROMPT = """You are an HR intake assistant. Extract structured leave request \
details from the employee's message below. Today's date is {today}.

Employee message: "{message}"

Extract these fields:
- leave_type: one of "annual", "sick", "unpaid", "bereavement", or null if unclear
- start_date: ISO format YYYY-MM-DD, or null if not stated or not resolvable
- end_date: ISO format YYYY-MM-DD, or null if not stated or not resolvable
- reason: short free-text reason, or null if not given

Rules:
- Resolve relative dates ("next week", "this Friday") using today's date as reference.
- If the employee gives a duration ("3 days off") but no explicit dates, leave start_date/end_date \
as null — do not guess which days. We will ask a clarifying question instead.
- If leave_type is ambiguous (e.g. just "time off"), leave it null rather than guessing "annual".

Respond with ONLY a JSON object, no preamble, no markdown fences:
{{"leave_type": ..., "start_date": ..., "end_date": ..., "reason": ...}}
"""


def intake_parse_node(state: LeaveRequestState) -> dict:
    llm = get_llm()
    prompt = EXTRACTION_PROMPT.format(
        today=date.today().isoformat(),
        message=state["raw_message"],
    )
    response = llm.invoke(prompt)

    try:
        extracted = json.loads(response.content.strip())
    except json.JSONDecodeError:
        # Fallback: treat as fully unparsed, ask for everything
        extracted = {"leave_type": None, "start_date": None, "end_date": None, "reason": None}

    # Merge with any previously parsed fields (multi-turn: earlier turns may have
    # already filled in some fields; don't let a later turn null them out)
    existing = state.get("parsed_request", {})
    merged = {**existing, **{k: v for k, v in extracted.items() if v is not None}}

    missing = [f for f in REQUIRED_FIELDS if not merged.get(f)]

    # Compute duration if both dates present
    if merged.get("start_date") and merged.get("end_date"):
        try:
            start = date.fromisoformat(merged["start_date"])
            end = date.fromisoformat(merged["end_date"])
            merged["duration_days"] = (end - start).days + 1
        except ValueError:
            pass

    return {
        "parsed_request": merged,
        "missing_fields": missing,
    }


def ask_clarification_node(state: LeaveRequestState) -> dict:
    missing = state["missing_fields"]
    field_prompts = {
        "leave_type": "what type of leave this is (annual, sick, unpaid, etc.)",
        "start_date": "the start date",
        "end_date": "the end date",
        "reason": "a brief reason for the leave",
    }
    asks = [field_prompts[f] for f in missing if f in field_prompts]
    question = (
        "Thanks for the request! Could you clarify " + "; and ".join(asks) + "?"
    )
    return {
        "response_message": question,
        "messages": [{"role": "agent", "content": question}],
    }
