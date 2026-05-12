"""Agent schemas and state definitions.

This module defines the core data models for the multi-agent system,
including AgentState, Message, and TaskResult.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class IntentType(str, Enum):
    """User intent types for classification."""

    REPAIR = "repair"           # 报事报修
    POLICY = "policy"           # 章程咨询
    ORDER = "order"             # 订单查询
    COMPARISON = "comparison"   # 对比分析
    OTHER = "other"             # 其他


class TaskComplexity(str, Enum):
    """Task complexity levels."""

    SIMPLE = "simple"   # 简单任务
    COMPLEX = "complex" # 复杂任务


class AgentMode(str, Enum):
    """Agent execution modes."""

    REACT = "react"             # ReAct Agent (简单任务)
    PLAN_EXECUTE = "plan_exec"  # Plan-and-Execute Agent (复杂任务)


class ModelProvider(str, Enum):
    """LLM model providers."""

    LOCAL = "local"   # 本地模型 (Ollama/Qwen)
    REMOTE = "remote" # 远程模型 (OpenAI/DeepSeek)


class MessageRole(str, Enum):
    """Message sender roles."""

    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class Message(BaseModel):
    """Chat message model."""

    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class TaskStep(BaseModel):
    """Single step in a task plan."""

    step_id: int
    description: str
    action: Optional[str] = None
    result: Optional[str] = None
    status: Literal["pending", "executing", "completed", "failed"] = "pending"


class Plan(BaseModel):
    """Execution plan for complex tasks."""

    steps: list[TaskStep] = Field(default_factory=list)
    current_step: int = 0

    def add_step(self, description: str) -> "Plan":
        """Add a step to the plan."""
        step = TaskStep(
            step_id=len(self.steps),
            description=description,
        )
        self.steps.append(step)
        return self

    def mark_completed(self, step_id: int, result: str) -> None:
        """Mark a step as completed."""
        for step in self.steps:
            if step.step_id == step_id:
                step.status = "completed"
                step.result = result
                break

    def get_pending_steps(self) -> list[TaskStep]:
        """Get pending steps."""
        return [s for s in self.steps if s.status == "pending"]


class TaskResult(BaseModel):
    """Result of task execution."""

    success: bool
    content: str = ""
    error: Optional[str] = None
    steps_taken: int = 0
    execution_time_ms: float = 0.0
    model_used: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentState(BaseModel):
    """Main state for LangGraph agent workflow."""

    session_id: str
    user_input: str = ""
    messages: list[Message] = Field(default_factory=list)

    # Intent and routing
    intent: Optional[IntentType] = None
    complexity: Optional[TaskComplexity] = None
    agent_mode: Optional[AgentMode] = None
    model_provider: Optional[ModelProvider] = None

    # ReAct agent state
    current_thought: Optional[str] = None
    current_action: Optional[str] = None
    current_observation: Optional[str] = None
    react_steps: int = 0
    react_max_steps: int = 10

    # Plan-and-Execute state
    plan: Optional[Plan] = None
    plan_step_results: list[str] = Field(default_factory=list)

    # Context management
    needs_compression: bool = False
    compression_count: int = 0

    # Result
    result: Optional[TaskResult] = None
    trace_id: str = ""

    def add_message(
        self,
        role: MessageRole,
        content: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> "AgentState":
        """Add a message to history."""
        self.messages.append(Message(
            role=role,
            content=content,
            metadata=metadata or {},
        ))
        return self

    def get_recent_messages(self, count: int = 10) -> list[Message]:
        """Get recent messages."""
        return self.messages[-count:] if self.messages else []

    def get_message_count(self) -> int:
        """Get total message count."""
        return len(self.messages)

    def estimate_tokens(self) -> int:
        """Estimate total token count."""
        total_chars = sum(len(m.content) for m in self.messages)
        return int(total_chars * 0.25)  # Rough estimate

    class Config:
        """Pydantic config."""

        arbitrary_types_allowed = True
