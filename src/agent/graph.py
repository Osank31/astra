from datetime import UTC, datetime

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.agent import nodes
from src.agent.state import AgentState
from src.schemas.result import FinalReport


def build_graph() -> StateGraph:
    """Route every branch through finalization before ending the run."""
    graph = StateGraph(AgentState)
    graph.add_node("validate", nodes.validate_target_node)
    graph.add_node("enumeration", nodes.enumeration_node)
    graph.add_node("analysis", nodes.analysis_node)
    graph.add_node("finalize", nodes.finalize_node)
    graph.add_edge(START, "validate")
    graph.add_conditional_edges("validate", nodes.route_after_validation)
    graph.add_conditional_edges("enumeration", nodes.route_after_enumeration)
    graph.add_edge("analysis", "finalize")
    graph.add_edge("finalize", END)
    return graph


def compile_graph() -> CompiledStateGraph:
    return build_graph().compile()


def run_agent(target_url: str) -> FinalReport:
    """Execute one lab assessment with fresh state."""
    workflow = compile_graph()
    initial: AgentState = {
        "target_url": target_url,
        "target_validated": False,
        "enumeration_result": None,
        "ai_analysis": None,
        "final_report": None,
        "errors": [],
        "started_at": datetime.now(UTC),
    }
    return workflow.invoke(initial)["final_report"]
