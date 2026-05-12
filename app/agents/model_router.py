"""Intelligent LLM model router.

This module provides ModelRouter class that automatically selects
appropriate LLM based on task complexity.
"""

import re
from typing import Protocol, Optional

from app.agents.schemas import AgentState, ModelProvider, TaskComplexity
from app.core.logging import get_logger


logger = get_logger(__name__)


class LLMClient(Protocol):
    """Protocol for LLM client interface."""

    async def ainvoke(self, prompt: str) -> str:
        """Invoke LLM asynchronously."""
        ...


class ModelRouter:
    """Routes tasks to appropriate LLM based on complexity.

    Strategy:
    - Simple tasks -> Local LLM (Ollama/Qwen) - fast, low cost
    - Complex tasks -> Remote LLM (OpenAI/DeepSeek) - more capable
    """

    # Thresholds for complexity detection
    TEXT_LENGTH_THRESHOLD = 100
    COMPLEX_KEYWORDS = [
        "对比", "比较", "分析", "报告", "总结", "评估",
        "difference", "compare", "analyze", "report", "summary",
        "影响", "原因", "方案", "建议", "预测", "趋势",
    ]
    SIMPLE_KEYWORDS = [
        "查", "看", "状态", "进度", "时间", "结果",
        "check", "status", "query", "what is", "when",
    ]

    def __init__(
        self,
        local_llm: Optional[LLMClient] = None,
        remote_llm: Optional[LLMClient] = None,
    ):
        self.local_llm = local_llm
        self.remote_llm = remote_llm

    def assess_complexity(self, text: str) -> TaskComplexity:
        """Assess task complexity based on input text.

        Args:
            text: User input text

        Returns:
            TaskComplexity: SIMPLE or COMPLEX
        """
        text_lower = text.lower()

        # Check for complex keywords
        complex_score = sum(
            1 for kw in self.COMPLEX_KEYWORDS
            if kw.lower() in text_lower
        )

        # Check for simple keywords
        simple_score = sum(
            1 for kw in self.SIMPLE_KEYWORDS
            if kw in text_lower
        )

        # Length check
        is_long = len(text) >= self.TEXT_LENGTH_THRESHOLD

        # Decision logic
        if complex_score >= 2 or (is_long and complex_score >= 1):
            logger.info("complexity_assessed", complexity="complex", text_length=len(text))
            return TaskComplexity.COMPLEX

        if is_long and simple_score == 0:
            logger.info("complexity_assessed", complexity="complex", text_length=len(text))
            return TaskComplexity.COMPLEX

        logger.info("complexity_assessed", complexity="simple", text_length=len(text))
        return TaskComplexity.SIMPLE

    def route(self, state: AgentState) -> ModelProvider:
        """Route to appropriate model provider based on complexity.

        Args:
            state: Current agent state

        Returns:
            ModelProvider: LOCAL or REMOTE
        """
        complexity = state.complexity or self.assess_complexity(state.user_input)

        if complexity == TaskComplexity.SIMPLE:
            if self.local_llm:
                logger.info("model_routed", provider="local", complexity=complexity.value)
                return ModelProvider.LOCAL
            logger.warning("local_llm_not_available", falling_back="remote")
            return ModelProvider.REMOTE

        logger.info("model_routed", provider="remote", complexity=complexity.value)
        return ModelProvider.REMOTE

    async def invoke_llm(
        self,
        state: AgentState,
        prompt: str,
    ) -> str:
        """Invoke appropriate LLM based on routing decision.

        Args:
            state: Current agent state
            prompt: Prompt to send to LLM

        Returns:
            str: LLM response

        Raises:
            ValueError: If no suitable LLM is available
        """
        provider = self.route(state)
        state.model_provider = provider

        if provider == ModelProvider.LOCAL and self.local_llm:
            return await self.local_llm.ainvoke(prompt)

        if provider == ModelProvider.REMOTE and self.remote_llm:
            return await self.remote_llm.ainvoke(prompt)

        raise ValueError(
            f"No LLM available for provider: {provider}. "
            "Please configure local_llm or remote_llm."
        )

    def set_local_llm(self, llm: LLMClient) -> None:
        """Set local LLM client."""
        self.local_llm = llm

    def set_remote_llm(self, llm: LLMClient) -> None:
        """Set remote LLM client."""
        self.remote_llm = llm


# Default router instance
model_router = ModelRouter()


def get_model_router() -> ModelRouter:
    """Get the global model router instance."""
    return model_router
