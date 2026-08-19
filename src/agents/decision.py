"""
Terminal decision nodes and the human-in-the-loop manager approval interrupt.
"""

from langgraph.types import interrupt
from src.graph.state import LeaveRequestState


def auto_approve_node(state: LeaveRequestState) -> dict:
    return {
        "final_status": "approved",
        "decision_path": "auto_approved",
    }


def auto_reject_node(state: LeaveRequestState) -> dict:
    return {
        "final_status": "rejected",
        "decision_path": "auto_rejected",
    }


def manager_approval_node(state: LeaveRequestState) -> dict:
    """
    Pauses graph execution and waits for external input (the manager's decision,
    delivered via Slack once wired in). `interrupt()` surfaces a payload that the
    calling layer (Slack handler) uses to render the approval prompt, and resumes
    the graph with whatever value is passed back into `Command(resume=...)`.
    """
    payload = {
        "type": "manager_approval_request",
        "employee_name": state["employee_profile"]["full_name"],
        "leave_type": state["parsed_request"]["leave_type"],
        "start_date": state["parsed_request"]["start_date"],
        "end_date": state["parsed_request"]["end_date"],
        "duration_days": state["parsed_request"].get("duration_days"),
        "reason": state["parsed_request"]["reason"],
        "eligibility_reasoning": state["eligibility_reasoning"],
        "manager_id": state.get("manager_id"),
    }

    # Execution pauses here until resumed with Command(resume={"decision": "approved"|"rejected"})
    decision = interrupt(payload)

    manager_decision = decision.get("decision")  # "approved" | "rejected"

    if manager_decision == "approved":
        return {
            "manager_decision": "approved",
            "final_status": "approved",
            "decision_path": "manager_approved",
        }
    else:
        return {
            "manager_decision": "rejected",
            "final_status": "rejected",
            "decision_path": "manager_rejected",
        }
