"""
Eligibility node: the core decision logic.

Deliberately rule-based, NOT LLM-decided — an HR system needs decisions to be
deterministic and auditable ("why was this approved/rejected" must trace back
to explicit policy, not an LLM's mood). The LLM is only used afterward to
phrase the human-readable reasoning text stored in the audit trail.

Decision rules (v1):
- auto_reject if: balance insufficient, OR notice period violated, OR no policy
  exists for this leave_type/employment_type combo (misconfigured / not eligible)
- auto_approve if: balance sufficient AND notice period met AND policy does NOT
  require manager approval
- needs_manager: everything else (policy requires approval, even if otherwise clean)
"""

from datetime import date
from src.agents.llm import get_llm
from src.graph.state import LeaveRequestState

REASONING_PROMPT = """You are an HR assistant writing a brief, professional explanation \
for a leave request decision. Be factual and concise (2-3 sentences max).

Decision: {decision}
Employee: {employee_name} ({employment_type})
Leave type: {leave_type}
Dates: {start_date} to {end_date} ({duration} days)
Balance: {used}/{allocated} days used ({remaining} remaining)
Notice given: {notice_days} days (policy requires {min_notice} days)
Policy requires manager approval: {requires_approval}

Write the reasoning that will be shown to the employee and stored in the audit log."""


def eligibility_check_node(state: LeaveRequestState) -> dict:
    parsed = state["parsed_request"]
    balance = state["leave_balance"]
    policy = state["policy"]
    employee = state["employee_profile"]

    duration = parsed.get("duration_days", 0)
    start_date = date.fromisoformat(parsed["start_date"])
    notice_days = (start_date - date.today()).days

    # --- No policy configured for this combination ---
    if not policy:
        result = "auto_reject"
        reason_facts = "No policy configured for this leave type and employment type combination."

    # --- No balance row exists ---
    elif not balance:
        result = "auto_reject"
        reason_facts = "No leave balance record found for this leave type."

    # --- Insufficient balance ---
    elif duration > balance.get("remaining", 0):
        result = "auto_reject"
        reason_facts = (
            f"Requested {duration} days exceeds remaining balance of {balance.get('remaining', 0)} days."
        )

    # --- Notice period violated ---
    elif notice_days < policy.get("min_notice_days", 0):
        result = "auto_reject"
        reason_facts = (
            f"Only {notice_days} days notice given; policy requires "
            f"{policy.get('min_notice_days', 0)} days minimum."
        )

    # --- Exceeds max consecutive days ---
    elif policy.get("max_consecutive_days") and duration > policy["max_consecutive_days"]:
        result = "needs_manager"
        reason_facts = (
            f"Requested {duration} days exceeds the standard max of "
            f"{policy['max_consecutive_days']} consecutive days — requires manager judgment."
        )

    # --- Policy requires manager approval regardless ---
    elif policy.get("requires_manager_approval"):
        result = "needs_manager"
        reason_facts = "Policy requires manager approval for this leave type."

    # --- Clear-cut approve ---
    else:
        result = "auto_approve"
        reason_facts = "Balance sufficient, notice period met, and policy permits auto-approval."

    # Generate human-readable reasoning via LLM (explanation only, not decision)
    llm = get_llm()
    prompt = REASONING_PROMPT.format(
        decision=result,
        employee_name=employee["full_name"],
        employment_type=employee["employment_type"],
        leave_type=parsed["leave_type"],
        start_date=parsed["start_date"],
        end_date=parsed["end_date"],
        duration=duration,
        used=balance.get("used", "N/A"),
        allocated=balance.get("allocated", "N/A"),
        remaining=balance.get("remaining", "N/A"),
        notice_days=notice_days,
        min_notice=policy.get("min_notice_days", "N/A"),
        requires_approval=policy.get("requires_manager_approval", "N/A"),
    )
    reasoning_text = llm.invoke(prompt).content.strip()

    return {
        "eligibility_result": result,
        "eligibility_reasoning": f"{reason_facts} {reasoning_text}",
    }


def route_after_eligibility(state: LeaveRequestState) -> str:
    """Conditional edge function — routes based on eligibility_result."""
    return state["eligibility_result"]
