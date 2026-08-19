"""
Tool functions for employee, balance, and policy lookups.
These are plain Python functions — wrapped as LangChain @tool in agents/tools.py
so they can be bound to the LLM. Kept separate here so they're independently
testable without any LangChain/agent machinery involved.
"""

from datetime import date
from src.tools.db import get_client


def get_employee_by_email(email: str) -> dict | None:
    """Fetch an employee record by email."""
    client = get_client()
    res = client.table("employees").select("*").eq("email", email).execute()
    return res.data[0] if res.data else None


def get_employee_by_id(employee_id: str) -> dict | None:
    """Fetch an employee record by id."""
    client = get_client()
    res = client.table("employees").select("*").eq("id", employee_id).execute()
    return res.data[0] if res.data else None


def get_manager_for_employee(employee_id: str) -> dict | None:
    """Fetch the manager record for a given employee."""
    employee = get_employee_by_id(employee_id)
    if not employee or not employee.get("manager_id"):
        return None
    return get_employee_by_id(employee["manager_id"])


def get_leave_balance(employee_id: str, leave_type: str, year: int | None = None) -> dict | None:
    """Fetch an employee's leave balance for a given leave_type and year (defaults to current year)."""
    year = year or date.today().year
    client = get_client()
    res = (
        client.table("leave_balances")
        .select("*")
        .eq("employee_id", employee_id)
        .eq("leave_type", leave_type)
        .eq("year", year)
        .execute()
    )
    return res.data[0] if res.data else None


def get_policy(leave_type: str, employment_type: str) -> dict | None:
    """Fetch the leave policy for a given leave_type + employment_type combination."""
    client = get_client()
    res = (
        client.table("leave_policies")
        .select("*")
        .eq("leave_type", leave_type)
        .eq("employment_type", employment_type)
        .execute()
    )
    return res.data[0] if res.data else None


def get_employee_leave_history(employee_id: str, limit: int = 10) -> list[dict]:
    """Fetch an employee's recent leave request history, most recent first."""
    client = get_client()
    res = (
        client.table("leave_requests")
        .select("*")
        .eq("employee_id", employee_id)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return res.data or []
