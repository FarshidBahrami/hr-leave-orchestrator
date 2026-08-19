"""
Graph assembly. Wires together all nodes from src/agents/ into the
full leave-request state machine, with conditional routing and a
checkpointer so multi-turn conversations (clarifications, manager
approval interrupts) can pause and resume correctly.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from src.graph.state import LeaveRequestState
from src.agents.intake import intake_parse_node, ask_clarification_node
from src.agents.fetch import fetch_employee_data_node
from src.agents.eligibility import eligibility_check_node, route_after_eligibility
from src.agents.decision import auto_approve_node, auto_reject_node, manager_approval_node
from src.agents.finalize import write_db_node, respond_node


def route_after_intake(state: LeaveRequestState) -> str:
    """If required fields are still missing, ask for clarification instead of proceeding."""
    return "ask_clarification" if state.get("missing_fields") else "fetch_employee_data"


def build_graph():
    graph = StateGraph(LeaveRequestState)

    # --- Register nodes ---
    graph.add_node("intake_parse", intake_parse_node)
    graph.add_node("ask_clarification", ask_clarification_node)
    graph.add_node("fetch_employee_data", fetch_employee_data_node)
    graph.add_node("eligibility_check", eligibility_check_node)
    graph.add_node("auto_approve", auto_approve_node)
    graph.add_node("auto_reject", auto_reject_node)
    graph.add_node("manager_approval", manager_approval_node)
    graph.add_node("write_db", write_db_node)
    graph.add_node("respond", respond_node)

    # --- Entry point ---
    graph.set_entry_point("intake_parse")

    # --- intake_parse branches: missing info -> ask, else -> fetch data ---
    graph.add_conditional_edges(
        "intake_parse",
        route_after_intake,
        {
            "ask_clarification": "ask_clarification",
            "fetch_employee_data": "fetch_employee_data",
        },
    )

    # ask_clarification ends this turn — graph resumes at intake_parse on next message
    graph.add_edge("ask_clarification", END)

    graph.add_edge("fetch_employee_data", "eligibility_check")

    # --- eligibility_check branches three ways ---
    graph.add_conditional_edges(
        "eligibility_check",
        route_after_eligibility,
        {
            "auto_approve": "auto_approve",
            "auto_reject": "auto_reject",
            "needs_manager": "manager_approval",
        },
    )

    # --- All decision paths converge on write_db, then respond ---
    graph.add_edge("auto_approve", "write_db")
    graph.add_edge("auto_reject", "write_db")
    graph.add_edge("manager_approval", "write_db")
    graph.add_edge("write_db", "respond")
    graph.add_edge("respond", END)

    # Checkpointer enables pause/resume across turns (clarifications) and
    # across the manager-approval interrupt. MemorySaver is fine for local
    # dev; swap for a persistent checkpointer (Postgres) for production.
    checkpointer = MemorySaver()

    return graph.compile(checkpointer=checkpointer)


# Compiled graph instance, ready to invoke
leave_graph = build_graph()
