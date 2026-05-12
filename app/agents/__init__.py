"""Multi-agent system for AI customer service.

This module provides the core agent infrastructure including:
- Router/Supervisor for intent recognition
- ReAct Agent for simple tasks
- Plan-and-Execute Agent for complex tasks
- ModelRouter for intelligent LLM selection
- Context compression for long conversations
- LangGraph StateGraph workflow
"""

from app.agents.context_compressor import ContextCompressor, get_context_compressor
from app.agents.graph import (
    create_agent_graph,
    create_agent_state,
    get_agent_graph,
    run_agent,
)
from app.agents.model_router import ModelProvider, ModelRouter, get_model_router
from app.agents.plan_execute_agent import PlanExecuteAgent, get_plan_execute_agent
from app.agents.react_agent import ReactAgent, get_react_agent
from app.agents.router import Router, get_router
from app.agents.schemas import (
    AgentMode,
    AgentState,
    IntentType,
    Message,
    MessageRole,
    ModelProvider,
    Plan,
    TaskComplexity,
    TaskResult,
    TaskStep,
)


__all__ = [
    # Schemas
    "AgentState",
    "AgentMode",
    "IntentType",
    "TaskComplexity",
    "TaskResult",
    "TaskStep",
    "Plan",
    "Message",
    "MessageRole",
    "ModelProvider",
    # Router
    "Router",
    "get_router",
    # Model Router
    "ModelRouter",
    "get_model_router",
    # ReAct Agent
    "ReactAgent",
    "get_react_agent",
    # Plan-and-Execute Agent
    "PlanExecuteAgent",
    "get_plan_execute_agent",
    # Context Compressor
    "ContextCompressor",
    "get_context_compressor",
    # Graph
    "create_agent_graph",
    "create_agent_state",
    "get_agent_graph",
    "run_agent",
]
