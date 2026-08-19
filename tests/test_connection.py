"""
Quick smoke test — run this first to confirm your .env is wired correctly
and Supabase is reachable before we build the LangGraph layer on top.

Run with: uv run python tests/test_connection.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.tools.employee_tools import get_employee_by_email, get_leave_balance, get_policy


def main():
    print("Testing Supabase connection...\n")

    # 1. Fetch a seeded employee
    employee = get_employee_by_email("employee.one@example.com")
    if not employee:
        print("FAILED: could not find seeded employee 'employee.one@example.com'")
        return
    print(f"Found employee: {employee['full_name']} ({employee['employment_type']})")

    # 2. Fetch their annual leave balance
    balance = get_leave_balance(employee["id"], "annual", 2026)
    if not balance:
        print("FAILED: could not find leave balance")
        return
    print(f"Annual leave balance: {balance['remaining']} days remaining "
          f"({balance['used']}/{balance['allocated']} used)")

    # 3. Fetch the applicable policy
    policy = get_policy("annual", employee["employment_type"])
    if not policy:
        print("FAILED: could not find policy")
        return
    print(f"Policy: min {policy['min_notice_days']} days notice, "
          f"requires_manager_approval={policy['requires_manager_approval']}")

    print("\nAll checks passed. Supabase connection is working correctly.")


if __name__ == "__main__":
    main()
