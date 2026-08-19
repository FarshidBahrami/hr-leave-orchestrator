"""
Tool functions that write/update leave requests and balances.
Separated from employee_tools.py (reads) since these are the
state-mutating operations — worth isolating for auditability.
"""

from datetime import datetime, date
from src.tools.db import get_client


def create_leave_request(
    employee_id: str,
    leave_type: str,
    start_date: str,
    end_date: str,
    duration_days: float,
    reason: str,
    thread_id: str,
) -> dict:
    """Insert a new leave request with status='pending'. Returns the created row."""
    client = get_client()
    res = (
        client.table("leave_requests")
        .insert(
            {
                "employee_id": employee_id,
                "leave_type": leave_type,
                "start_date": start_date,
                "end_date": end_date,
                "duration_days": duration_days,
                "reason": reason,
                "status": "pending",
                "thread_id": thread_id,
            }
        )
        .execute()
    )
    return res.data[0]


def decide_leave_request(
    request_id: str,
    status: str,  # 'approved' | 'rejected'
    decision_path: str,  # 'auto_approved' | 'auto_rejected' | 'manager_approved' | 'manager_rejected'
    reasoning: str,
    approver_id: str | None = None,
) -> dict:
    """Update a leave request with the final decision. Writes the audit trail (reasoning)."""
    client = get_client()
    res = (
        client.table("leave_requests")
        .update(
            {
                "status": status,
                "decision_path": decision_path,
                "reasoning": reasoning,
                "approver_id": approver_id,
                "decided_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", request_id)
        .execute()
    )
    return res.data[0]


def deduct_leave_balance(employee_id: str, leave_type: str, days: float, year: int | None = None) -> dict:
    """Increment `used` on the employee's leave balance row after an approval."""
    year = year or date.today().year
    client = get_client()
    current = (
        client.table("leave_balances")
        .select("*")
        .eq("employee_id", employee_id)
        .eq("leave_type", leave_type)
        .eq("year", year)
        .execute()
    )
    if not current.data:
        raise ValueError(f"No balance row found for employee={employee_id}, leave_type={leave_type}, year={year}")

    row = current.data[0]
    new_used = row["used"] + days
    res = (
        client.table("leave_balances")
        .update({"used": new_used})
        .eq("id", row["id"])
        .execute()
    )
    return res.data[0]


def log_conversation_message(thread_id: str, role: str, content: str, employee_id: str | None = None) -> None:
    """Append a message to the conversation log for this thread (audit + debugging)."""
    client = get_client()
    client.table("conversation_messages").insert(
        {
            "thread_id": thread_id,
            "employee_id": employee_id,
            "role": role,
            "content": content,
        }
    ).execute()
