"""LangGraph state machine for the disruption control loop.

    ingest_event
        ├── already processed ─────────────────────────────────► END
        └── analyze_impact
                └── generate_route_options
                        └── validate_constraints
                                └── optimize_decision
                                        └── check_approval_requirement
                                                ├── escalate ──► await_human_approval ──► END
                                                └── execute ───► execute_plan ─────────► END

The two conditional edges are the real decision points of the product: the
idempotency guard, and the human-in-the-loop gate that blocks execution when
additional cost exceeds the threshold or risk is HIGH/CRITICAL.
"""

from __future__ import annotations

from functools import lru_cache

from app.agents import nodes
from app.agents.state import SupplyChainState


def route_after_ingest(state: SupplyChainState) -> str:
    """Skip the whole plan if this disruption was already processed."""
    return "already_processed" if state.get("already_processed") else "continue"


def route_after_approval_gate(state: SupplyChainState) -> str:
    """The HITL gate. Autonomous execution only when the gate is clear."""
    return "escalate" if state.get("approval_required") else "execute"


def build_graph():
    """Construct the uncompiled StateGraph. Kept separate so tests can inspect it."""
    from langgraph.graph import END, START, StateGraph

    graph = StateGraph(SupplyChainState)

    graph.add_node("ingest_event", nodes.ingest_event)
    graph.add_node("analyze_impact", nodes.analyze_impact)
    graph.add_node("generate_route_options", nodes.generate_route_options)
    graph.add_node("validate_constraints", nodes.validate_constraints)
    graph.add_node("optimize_decision", nodes.optimize_decision)
    graph.add_node("check_approval_requirement", nodes.check_approval_requirement)
    graph.add_node("await_human_approval", nodes.await_human_approval)
    graph.add_node("execute_plan", nodes.execute_plan)

    graph.add_edge(START, "ingest_event")
    graph.add_conditional_edges(
        "ingest_event",
        route_after_ingest,
        {"already_processed": END, "continue": "analyze_impact"},
    )
    graph.add_edge("analyze_impact", "generate_route_options")
    graph.add_edge("generate_route_options", "validate_constraints")
    graph.add_edge("validate_constraints", "optimize_decision")
    graph.add_edge("optimize_decision", "check_approval_requirement")
    graph.add_conditional_edges(
        "check_approval_requirement",
        route_after_approval_gate,
        {"escalate": "await_human_approval", "execute": "execute_plan"},
    )
    graph.add_edge("await_human_approval", END)
    graph.add_edge("execute_plan", END)

    return graph


@lru_cache(maxsize=1)
def get_compiled_graph():
    """Compile once per process. The graph is stateless; the session comes from config.

    No checkpointer is attached on purpose: the database already holds the
    durable incident, decision, and approval state, so a second copy in a
    graph checkpoint would be a competing source of truth.
    """
    return build_graph().compile()


def graph_mermaid() -> str:
    """Mermaid source for the compiled graph, used by the architecture endpoint."""
    return get_compiled_graph().get_graph().draw_mermaid()
