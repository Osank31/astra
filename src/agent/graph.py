import logging
from datetime import UTC, datetime

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from src.agent import nodes
from src.agent.state import AgentState
from src.logging_config import configure_logging
from src.schemas.result import FinalReport

logger = logging.getLogger(__name__)


def build_graph() -> StateGraph:
    """Route every branch through finalization before ending the run."""
    graph = StateGraph(AgentState)
    logger.info("Created state graph")
    graph.add_node("validate", nodes.validate_target_node)
    graph.add_node("enumeration", nodes.enumeration_node)
    graph.add_node("analysis", nodes.analysis_node)
    graph.add_node("sample", nodes.sample_node)
    graph.add_node("finalize", nodes.finalize_node)
    logger.info("Registered workflow nodes: validate, enumeration, analysis, sample, finalize")
    graph.add_edge(START, "validate")
    graph.add_conditional_edges("validate", nodes.route_after_validation)
    graph.add_conditional_edges(
        "enumeration", nodes.route_after_enumeration, ["analysis", "sample", "finalize"]
    )
    graph.add_edge(["analysis", "sample"], "finalize")
    graph.add_edge("finalize", END)
    logger.info("Connected graph edges and conditional routes")
    return graph


def compile_graph() -> CompiledStateGraph:
    workflow = build_graph().compile()
    logger.info("Compiled workflow")
    return workflow


def run_agent(target_url: str) -> FinalReport:
    """Execute one lab assessment with fresh state."""
    configure_logging()
    logger.info("Starting agent run")
    workflow = compile_graph()
    initial: AgentState = {
        "target_url": target_url,
        "target_validated": False,
        "enumeration_result": None,
        "ai_analysis": None,
        "simple_passwords": None,
        "final_report": None,
        "errors": [],
        "started_at": datetime.now(UTC),
    }
    logger.info("Initialized agent state and starting workflow")
    try:
        report = workflow.invoke(initial)["final_report"]
    except Exception as exc:
        logger.error("Workflow aborted (%s)", type(exc).__name__)
        raise
    logger.info(
        "Workflow finished in %.3f s with %d errors",
        report.duration_seconds,
        len(report.errors),
    )
    return report
