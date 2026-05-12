"""LangGraph StateGraph for multi-agent orchestration.

This module defines the complete agent workflow using LangGraph's
StateGraph with nodes for intent recognition, model routing,
agent execution, and result summarization.
"""

import uuid
from typing import Annotated, Literal, Optional

from langgraph.graph import StateGraph, END

from app.agents.model_router import get_model_router, ModelRouter
from app.agents.plan_execute_agent import get_plan_execute_agent, PlanExecuteAgent
from app.agents.react_agent import get_react_agent, ReactAgent
from app.agents.router import get_router, Router
from app.agents.schemas import (
    AgentMode,
    AgentState,
    MessageRole,
    TaskResult,
)
from app.core.logging import get_logger


logger = get_logger(__name__)


def create_agent_state(
    session_id: Optional[str] = None,
    user_input: str = "",
    trace_id: str = "",
) -> AgentState:
    """Create initial agent state.

    Args:
        session_id: Optional session ID
        user_input: User input text
        trace_id: Trace ID for logging

    Returns:
        AgentState: Initial state
    """
    return AgentState(
        session_id=session_id or str(uuid.uuid4()),
        user_input=user_input,
        trace_id=trace_id,
    )


# Node functions
async def intent_recognition_node(state: AgentState) -> AgentState:
    """Node: Recognize user intent and assess complexity.

    Args:
        state: Current agent state

    Returns:
        AgentState: Updated state with intent and complexity
    """
    logger.info("node_executing", node="intent_recognition", input=state.user_input[:50])

    router = get_router()
    state = await router.process_async(state)

    logger.info(
        "intent_recognition_complete",
        intent=state.intent.value if state.intent else None,
        complexity=state.complexity.value if state.complexity else None,
    )

    return state


async def model_selection_node(state: AgentState) -> AgentState:
    """Node: Select appropriate LLM model.

    Args:
        state: Current agent state

    Returns:
        AgentState: Updated state with model selection
    """
    logger.info("node_executing", node="model_selection")

    model_router = get_model_router()
    model_provider = model_router.route(state)
    state.model_provider = model_provider

    logger.info("model_selected", provider=model_provider.value)

    return state


async def execute_react_agent_node(state: AgentState) -> AgentState:
    """Node: Execute ReAct agent for simple tasks.

    Args:
        state: Current agent state

    Returns:
        AgentState: Updated state with execution result
    """
    logger.info("node_executing", node="react_agent", session_id=state.session_id)

    react_agent = get_react_agent()
    state = await react_agent.execute(state)

    logger.info("react_agent_complete", success=state.result.success if state.result else False)

    return state


async def execute_plan_execute_agent_node(state: AgentState) -> AgentState:
    """Node: Execute Plan-and-Execute agent for complex tasks.

    Args:
        state: Current agent state

    Returns:
        AgentState: Updated state with execution result
    """
    logger.info("node_executing", node="plan_execute_agent", session_id=state.session_id)

    plan_execute_agent = get_plan_execute_agent()
    state = await plan_execute_agent.execute(state)

    logger.info("plan_execute_agent_complete", success=state.result.success if state.result else False)

    return state


async def result_summarization_node(state: AgentState) -> AgentState:
    """Node: Summarize and format final result.

    Args:
        state: Current agent state

    Returns:
        AgentState: Updated state with final result
    """
    logger.info("node_executing", node="result_summarization")

    if not state.result:
        state.result = TaskResult(
            success=False,
            error="No execution result found",
        )
        return state

    # Add final result message
    state.add_message(
        MessageRole.ASSISTANT,
        state.result.content,
        {"final_result": True, "agent_mode": state.agent_mode.value if state.agent_mode else None},
    )

    logger.info(
        "result_summarization_complete",
        success=state.result.success,
        steps_taken=state.result.steps_taken,
    )

    return state


def route_to_agent(state: AgentState) -> Literal["react_agent", "plan_execute_agent"]:
    """Conditional edge: Route to appropriate agent based on mode.

    Args:
        state: Current agent state

    Returns:
        str: Next node name
    """
    if state.agent_mode == AgentMode.PLAN_EXECUTE:
        logger.info("route_decision", next="plan_execute_agent")
        return "plan_execute_agent"

    logger.info("route_decision", next="react_agent")
    return "react_agent"


def should_continue(state: AgentState) -> Literal["result_summarization", "react_agent", "plan_execute_agent"]:
    """Conditional edge: Determine if task is complete.

    Args:
        state: Current agent state

    Returns:
        str: Next node name or END
    """
    if state.result and state.result.success:
        return "result_summarization"

    # If not successful, could retry or end
    if state.result and not state.result.success:
        logger.warning("task_incomplete", error=state.result.error)

    return "result_summarization"


def create_agent_graph() -> StateGraph:
    """Create the main agent workflow graph.

    Returns:
        StateGraph: Compiled LangGraph
    """
    # Define the graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("intent_recognition", intent_recognition_node)
    workflow.add_node("model_selection", model_selection_node)
    workflow.add_node("react_agent", execute_react_agent_node)
    workflow.add_node("plan_execute_agent", execute_plan_execute_agent_node)
    workflow.add_node("result_summarization", result_summarization_node)

    # Set entry point
    workflow.set_entry_point("intent_recognition")

    # Add edges
    workflow.add_edge("intent_recognition", "model_selection")
    workflow.add_edge("model_selection", "react_agent", condition=route_to_agent)

    # Add conditional routing from agents to summarization
    workflow.add_conditional_edges(
        "react_agent",
        should_continue,
        {
            "result_summarization": "result_summarization",
            "react_agent": "react_agent",  # Could retry
        },
    )

    workflow.add_conditional_edges(
        "plan_execute_agent",
        should_continue,
        {
            "result_summarization": "result_summarization",
            "plan_execute_agent": "plan_execute_agent",  # Could retry
        },
    )

    # Set exit point
    workflow.add_edge("result_summarization", END)

    return workflow


# Compile the graph once at module level
_agent_graph: Optional[StateGraph] = None


def get_agent_graph() -> StateGraph:
    """Get the compiled agent graph.

    Returns:
        StateGraph: Compiled LangGraph
    """
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = create_agent_graph().compile()
    return _agent_graph


async def run_agent(
    user_input: str,
    session_id: Optional[str] = None,
    trace_id: str = "",
) -> AgentState:
    """Run the complete agent workflow.

    Args:
        user_input: User input text
        session_id: Optional session ID
        trace_id: Trace ID for logging

    Returns:
        AgentState: Final agent state with result
    """
    logger.info("agent_workflow_starting", user_input=user_input[:100], session_id=session_id)

    # Create initial state
    initial_state = create_agent_state(
        session_id=session_id,
        user_input=user_input,
        trace_id=trace_id,
    )

    # Run the graph
    graph = get_agent_graph()
    final_state = await graph.ainvoke(initial_state)

    logger.info(
        "agent_workflow_complete",
        success=final_state.result.success if final_state.result else False,
        steps=final_state.result.steps_taken if final_state.result else 0,
    )

    return final_state
