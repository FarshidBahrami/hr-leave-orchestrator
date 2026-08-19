"""
Final nodes: persist the decision to Supabase (creating the leave_request row
if it doesn't exist yet, deducting balance on approval) and compose the
response message shown to the employee.
"""

from src.graph.state import LeaveRequestState
from src.tools.leave_tools import create_leave_request, decide_leave_request, deduct_leave_balance


def write_db_node(state: LeaveRequestState) -> dict:
    parsed = state["parsed_request"]

    # Create the leave_requests row now that we have a final decision
    request_row = create_leave_request(
        employee_id=state["employee_id"],
        leave_type=parsed["leave_type"],
        start_date=parsed["start_date"],
        end_date=parsed["end_date"],
        duration_days=parsed.get("duration_days", 0),
        reason=parsed["reason"],
        thread_id=state["thread_id"],
    )

    approver_id = state.get("manager_id") if state["decision_path"].startswith("manager") else None

    decide_leave_request(
        request_id=request_row["id"],
        status=state["final_status"],
        decision_path=state["decision_path"],
        reasoning=state.get("eligibility_reasoning", ""),
        approver_id=approver_id,
    )

    if state["final_status"] == "approved":
        deduct_leave_balance(
            employee_id=state["employee_id"],
            leave_type=parsed["leave_type"],
            days=parsed.get("duration_days", 0),
        )

    return {"leave_request_id": request_row["id"]}


def respond_node(state: LeaveRequestState) -> dict:
    parsed = state["parsed_request"]
    status = state["final_status"]

    if status == "approved":
        message = (
            f"Your {parsed['leave_type']} leave from {parsed['start_date']} to "
            f"{parsed['end_date']} has been approved. {state.get('eligibility_reasoning', '')}"
        )
    else:
        message = (
            f"Your {parsed['leave_type']} leave request from {parsed['start_date']} to "
            f"{parsed['end_date']} was not approved. {state.get('eligibility_reasoning', '')}"
        )

    return {
        "response_message": message,
        "messages": [{"role": "agent", "content": message}],
    }
