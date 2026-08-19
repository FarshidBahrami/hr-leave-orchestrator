"""
Resolves a Slack user ID to an internal employee_id (and vice versa for
sending manager notifications). Employees are matched to Slack users
by the `slack_user_id` column on the employees table.
"""

from src.tools.db import get_client


def get_employee_by_slack_id(slack_user_id: str) -> dict | None:
    client = get_client()
    res = client.table("employees").select("*").eq("slack_user_id", slack_user_id).execute()
    return res.data[0] if res.data else None


def link_slack_id(employee_id: str, slack_user_id: str) -> None:
    """One-time helper to associate a Slack user ID with an existing employee row."""
    client = get_client()
    client.table("employees").update({"slack_user_id": slack_user_id}).eq("id", employee_id).execute()
