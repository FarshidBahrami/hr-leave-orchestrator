"""
Main Slack bot. Runs in Socket Mode (no public URL needed for local dev).

Two flows:
1. Employee DMs the bot -> resolved to employee_id -> fed into the LangGraph
   thread for that employee -> bot replies with the agent's response.
2. Graph hits `needs_manager` -> interrupt() pauses -> we DM the manager an
   approval prompt with buttons -> button click resumes the graph via
   Command(resume=...).

Run with: uv run python src/slack/bot.py
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from langgraph.types import Command

from src.config.settings import settings
from src.graph.build import leave_graph
from src.tools.slack_identity import get_employee_by_slack_id
from src.tools.employee_tools import get_employee_by_id
from src.tools.leave_tools import log_conversation_message
from src.slack.blocks import build_approval_blocks

app = App(token=settings.SLACK_BOT_TOKEN, signing_secret=settings.SLACK_SIGNING_SECRET)

# In-memory map: slack_user_id -> active thread_id.
# A real production system would persist this (e.g. a Supabase table),
# but for local/demo purposes in-memory is fine — restarting the bot
# just starts fresh conversations.
active_threads: dict[str, str] = {}

# Maps a graph thread_id -> the manager's Slack user ID, so once the
# interrupt resumes we know who to notify with the final outcome.
pending_manager_threads: dict[str, str] = {}


def get_or_create_thread_id(slack_user_id: str) -> str:
    if slack_user_id not in active_threads:
        import uuid
        active_threads[slack_user_id] = str(uuid.uuid4())
    return active_threads[slack_user_id]


def run_graph_turn(employee_id: str, thread_id: str, message: str, slack_user_id: str, channel: str):
    """
    Invokes the graph for one turn. Handles three outcomes:
    - graph pauses on `ask_clarification` -> reply with the clarifying question
    - graph pauses on `manager_approval` interrupt -> notify the manager
    - graph completes -> reply with the final decision
    """
    config = {"configurable": {"thread_id": thread_id}}

    log_conversation_message(thread_id, "employee", message, employee_id)

    result = leave_graph.invoke(
        {
            "employee_id": employee_id,
            "thread_id": thread_id,
            "raw_message": message,
            "messages": [{"role": "employee", "content": message}],
        },
        config=config,
    )

    # Check if we're paused on the manager_approval interrupt
    state = leave_graph.get_state(config)
    if state.next and "manager_approval" in state.next:
        # The interrupt payload is available via state.tasks[0].interrupts[0].value
        interrupt_payload = state.tasks[0].interrupts[0].value
        manager_employee_id = interrupt_payload.get("manager_id")
        manager = get_employee_by_id(manager_employee_id) if manager_employee_id else None
        # Fallback: if manager isn't linked to a Slack ID yet, this will need
        # manual linking via link_slack_id() — see src/tools/slack_identity.py
        if manager and manager.get("slack_user_id"):
            manager_slack_id = manager["slack_user_id"]
            pending_manager_threads[thread_id] = slack_user_id  # remember who to notify back

            dm = app.client.conversations_open(users=manager_slack_id)
            manager_channel = dm["channel"]["id"]
            app.client.chat_postMessage(
                channel=manager_channel,
                blocks=build_approval_blocks(interrupt_payload, thread_id),
                text="A leave request needs your approval.",
            )
            app.client.chat_postMessage(
                channel=channel,
                text="Your request has been sent to your manager for approval. You'll be notified once they respond.",
            )
        else:
            app.client.chat_postMessage(
                channel=channel,
                text="Your request needs manager approval, but your manager isn't linked to Slack yet. "
                     "Please contact HR directly.",
            )
        return

    # Otherwise, graph either asked for clarification or completed —
    # in both cases `response_message` holds what to say back.
    response_text = result.get("response_message", "Something went wrong processing your request.")
    log_conversation_message(thread_id, "agent", response_text, employee_id)
    app.client.chat_postMessage(channel=channel, text=response_text)

    # If this request reached a final decision (approved/rejected), the
    # conversation for THIS request is done. Clear the thread mapping so
    # the next message starts a brand new thread instead of merging into
    # this request's leftover parsed_request state.
    if result.get("final_status"):
        active_threads.pop(slack_user_id, None)


@app.event("message")
def handle_dm(event, say):
    # Ignore bot's own messages and message subtypes (edits, etc.)
    if event.get("bot_id") or event.get("subtype"):
        return
    if event.get("channel_type") != "im":
        return

    slack_user_id = event["user"]
    text = event["text"]
    channel = event["channel"]

    employee = get_employee_by_slack_id(slack_user_id)
    if not employee:
        say("I couldn't find your employee record. Please ask HR to link your Slack account.")
        return

    thread_id = get_or_create_thread_id(slack_user_id)
    run_graph_turn(employee["id"], thread_id, text, slack_user_id, channel)


@app.action("approve_leave")
def handle_approve(ack, body, action):
    ack()
    _resume_manager_decision(body, action, "approved")


@app.action("reject_leave")
def handle_reject(ack, body, action):
    ack()
    _resume_manager_decision(body, action, "rejected")


def _resume_manager_decision(body, action, decision: str):
    thread_id = action["value"]
    config = {"configurable": {"thread_id": thread_id}}

    result = leave_graph.invoke(Command(resume={"decision": decision}), config=config)

    # Notify the employee who originally made the request
    employee_slack_id = pending_manager_threads.pop(thread_id, None)
    if employee_slack_id:
        dm = app.client.conversations_open(users=employee_slack_id)
        app.client.chat_postMessage(
            channel=dm["channel"]["id"],
            text=result.get("response_message", f"Your leave request was {decision}."),
        )
        # Request is now finalized — clear this employee's active thread
        # so their next message starts a fresh request instead of merging.
        active_threads.pop(employee_slack_id, None)

    # Update the manager's message to show the outcome (remove buttons)
    app.client.chat_update(
        channel=body["channel"]["id"],
        ts=body["message"]["ts"],
        text=f"Decision recorded: {decision}.",
        blocks=[
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"✅ *Decision recorded: {decision}*"},
            }
        ],
    )


if __name__ == "__main__":
    handler = SocketModeHandler(app, settings.SLACK_APP_TOKEN)
    print("HR Leave Bot is running (Socket Mode)...")
    handler.start()