"""
Fetch node: pulls the employee profile, current leave balance, and applicable
policy from Supabase. Pure data-gathering, no reasoning — keeps eligibility_check
focused purely on decision logic.
"""

from datetime import date
from src.graph.state import LeaveRequestState
from src.tools.employee_tools import get_employee_by_id, get_leave_balance, get_policy


def fetch_employee_data_node(state: LeaveRequestState) -> dict:
    employee_id = state["employee_id"]
    parsed = state["parsed_request"]

    employee = get_employee_by_id(employee_id)
    if not employee:
        raise ValueError(f"No employee found with id={employee_id}")

    leave_type = parsed["leave_type"]
    year = date.fromisoformat(parsed["start_date"]).year if parsed.get("start_date") else date.today().year

    balance = get_leave_balance(employee_id, leave_type, year)
    policy = get_policy(leave_type, employee["employment_type"])

    return {
        "employee_profile": employee,
        "leave_balance": balance or {},
        "policy": policy or {},
        "manager_id": employee.get("manager_id"),
    }
