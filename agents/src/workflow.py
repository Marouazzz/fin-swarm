from langgraph.graph import END, START, StateGraph

from routing import SUPPORTED_AGENTS, route_after_critic, route_after_supervisor
from utils.state import InvestigationInput, InvestigationState


def build_graph(*, initialize_investigation, supervisor, graph_investigator,
                behavioral_analyst, historical_investigator,
                compliance, critic, finalize, unresolved):
    builder = StateGraph(InvestigationState, input_schema=InvestigationInput)
    builder.add_node("initialize", initialize_investigation)
    builder.add_node("supervisor", supervisor)
    builder.add_node("graph_investigator", graph_investigator)
    builder.add_node("behavioral_analyst", behavioral_analyst)
    builder.add_node("historical_investigator", historical_investigator)
    builder.add_node("compliance", compliance)
    builder.add_node("critic", critic)
    builder.add_node("finalize", finalize)
    builder.add_node("unresolved", unresolved)

    builder.add_edge(START, "initialize")
    builder.add_edge("initialize", "supervisor")
    builder.add_conditional_edges("supervisor", route_after_supervisor, sorted(SUPPORTED_AGENTS))
    # Specialists run in the same step, so the critic receives all their updates.
    for specialist in SUPPORTED_AGENTS:
        builder.add_edge(specialist, "critic")
    builder.add_conditional_edges(
        "critic", route_after_critic, ["supervisor", "finalize", "unresolved"]
    )
    builder.add_edge("finalize", END)
    builder.add_edge("unresolved", END)
    return builder.compile()
