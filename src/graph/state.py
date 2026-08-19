"""
State schema for the leave request graph. This is the single object
threaded through every node — each node reads what it needs and returns
a partial update that LangGraph merges in.
"""

from typing import TypedDict, Literal, Optional, Annotated
from operator import add


class ParsedRequest(TypedDict, total=False):
    leave_type: Optional[str]       # 'annual' | 'sick' | 'unpaid' | ...
    start_date: Optional[str]       # ISO date string
    end_date: Optional[str]         # ISO date string
    duration_days: Optional[float]
    reason: Optional[str]


class LeaveRequestState(TypedDict, total=False):
    # --- identity & thread ---
    employee_id: str
    thread_id: str

    # --- conversation ---
    # `add` reducer: each node appends messages rather than overwriting the list
    messages: Annotated[list[dict], add]
    raw_message: str  # the latest incoming message being processed this turn

    # --- extraction ---
    parsed_request: ParsedRequest
    missing_fields: list[str]

    # --- looked-up context ---
    employee_profile: dict
    leave_balance: dict
    policy: dict

    # --- eligibility reasoning ---
    eligibility_result: Literal["auto_approve", "auto_reject", "needs_manager"]
    eligibility_reasoning: str

    # --- manager step ---
    manager_decision: Optional[Literal["approved", "rejected"]]
    manager_id: Optional[str]

    # --- final outcome ---
    final_status: Literal["approved", "rejected", "pending"]
    decision_path: Literal["auto_approved", "auto_rejected", "manager_approved", "manager_rejected"]
    leave_request_id: Optional[str]
    response_message: str
