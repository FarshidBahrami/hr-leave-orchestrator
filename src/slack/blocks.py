"""
Builds the Slack Block Kit message shown to a manager when a leave request
needs their judgment call (the `needs_manager` interrupt payload).
"""


def build_approval_blocks(payload: dict, thread_id: str) -> list[dict]:
    return [
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": (
                    f"*Leave request needs your approval*\n"
                    f"*Employee:* {payload['employee_name']}\n"
                    f"*Type:* {payload['leave_type']}\n"
                    f"*Dates:* {payload['start_date']} to {payload['end_date']} "
                    f"({payload.get('duration_days', '?')} days)\n"
                    f"*Reason:* {payload['reason']}"
                ),
            },
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*System assessment:*\n{payload['eligibility_reasoning']}",
            },
        },
        {
            "type": "actions",
            "block_id": f"approval_actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Approve"},
                    "style": "primary",
                    "action_id": "approve_leave",
                    "value": thread_id,
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Reject"},
                    "style": "danger",
                    "action_id": "reject_leave",
                    "value": thread_id,
                },
            ],
        },
    ]
