"""
One-time setup helper: links a Slack user ID to an existing employee row.
Needed because v1 has no self-service Slack onboarding — employee/manager
Slack IDs are linked manually for the demo.

Find your Slack user ID: click your profile picture in Slack -> "View profile"
-> "More" (kebab menu) -> "Copy member ID". It looks like "U0123ABCXYZ".

Usage:
  uv run python scripts/link_slack_id.py <employee_email> <slack_user_id>

Example:
  uv run python scripts/link_slack_id.py sara.manager@example.com U0123ABCXYZ
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.tools.employee_tools import get_employee_by_email
from src.tools.slack_identity import link_slack_id


def main():
    if len(sys.argv) != 3:
        print("Usage: uv run python scripts/link_slack_id.py <employee_email> <slack_user_id>")
        sys.exit(1)

    email, slack_user_id = sys.argv[1], sys.argv[2]

    employee = get_employee_by_email(email)
    if not employee:
        print(f"No employee found with email: {email}")
        sys.exit(1)

    link_slack_id(employee["id"], slack_user_id)
    print(f"Linked {employee['full_name']} ({email}) to Slack user {slack_user_id}")


if __name__ == "__main__":
    main()
