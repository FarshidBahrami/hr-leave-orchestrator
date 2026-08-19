"""
End-to-end graph test — runs real requests through the compiled LangGraph
against Supabase and Groq. Covers the auto_approve and auto_reject paths.
The needs_manager path is left for manual testing once Slack is wired in,
since it requires a live interrupt/resume via Slack.

Run with: uv run python tests/test_graph.py
"""

import sys
import os
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.graph.build import leave_graph

EMPLOYEE_ONE_ID = "33333333-3333-3333-3333-333333333333"  # full_time, sick leave = no manager approval needed


def run_case(label: str, employee_id: str, message: str):
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    print(f"\n{'=' * 60}")
    print(f"CASE: {label}")
    print(f"Message: \"{message}\"")
    print("=" * 60)

    result = leave_graph.invoke(
        {
            "employee_id": employee_id,
            "thread_id": thread_id,
            "raw_message": message,
            "messages": [{"role": "employee", "content": message}],
        },
        config=config,
    )

    if result.get("missing_fields"):
        print(f"CLARIFICATION NEEDED: {result.get('response_message')}")
    else:
        print(f"RESULT: {result.get('final_status')} ({result.get('decision_path')})")
        print(f"RESPONSE: {result.get('response_message')}")


def main():
    # Case 1: short sick leave, notice=0 required, policy doesn't require manager approval -> auto_approve
    run_case(
        "Auto-approve (sick leave, sufficient balance, no notice requirement)",
        EMPLOYEE_ONE_ID,
        "I'm feeling unwell, need 1 day of sick leave today.",
    )

    # Case 2: annual leave but insufficient notice -> auto_reject
    run_case(
        "Auto-reject (annual leave, insufficient notice period)",
        EMPLOYEE_ONE_ID,
        "Requesting annual leave for today only, personal reasons.",
    )

    # Case 3: missing info -> ask_clarification
    run_case(
        "Clarification needed (vague request)",
        EMPLOYEE_ONE_ID,
        "Hey, need some time off soon.",
    )


if __name__ == "__main__":
    main()
