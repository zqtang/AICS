"""Router/Supervisor for intent recognition and task routing.

This module implements the Supervisor pattern that analyzes user input,
classifies intent, and routes to appropriate agents.
"""

import re
from typing import Optional

from app.agents.model_router import ModelRouter, get_model_router
from app.agents.schemas import (
    AgentMode,
    AgentState,
    IntentType,
    MessageRole,
    TaskComplexity,
    TaskResult,
)
from app.core.logging import get_logger


logger = get_logger(__name__)


# Intent classification keywords
INTENT_PATTERNS = {
    IntentType.REPAIR: [
        r"报修", r"维修", r"损坏", r"故障", r"坏了", r"需要修",
        r"repair", r"fix", r"broken", r"malfunction",
    ],
    IntentType.POLICY: [
        r"政策", r"规定", r"章程", r"制度", r"条例", r"规范",
        r"policy", r"regulation", r"rule", r"guideline",
    ],
    IntentType.ORDER: [
        r"订单", r"进度", r"查询", r"状态", r"工单", r"单号",
        r"order", r"status", r"progress", r"tracking",
    ],
    IntentType.COMPARISON: [
        r"对比", r"比较", r"差异", r"区别", r"不同",
        r"compare", r"difference", r"vs", r"versus",
    ],
}


class Router:
    """Supervisor that routes user input to appropriate agent.

    Responsibilities:
    1. Intent recognition - classify user intent
    2. Complexity assessment - determine task complexity
    3. Agent selection - choose appropriate agent mode
    """

    def __init__(self, model_router: Optional[ModelRouter] = None):
        self.model_router = model_router or get_model_router()

    def recognize_intent(self, text: str) -> IntentType:
        """Recognize user intent from input text.

        Args:
            text: User input text

        Returns:
            IntentType: Recognized intent type
        """
        text_lower = text.lower()

        for intent, patterns in INTENT_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    logger.info("intent_recognized", intent=intent.value, pattern=pattern)
                    return intent

        logger.info("intent_recognized", intent=IntentType.OTHER.value)
        return IntentType.OTHER

    def assess_complexity(self, text: str) -> TaskComplexity:
        """Assess task complexity using model router.

        Args:
            text: User input text

        Returns:
            TaskComplexity: SIMPLE or COMPLEX
        """
        return self.model_router.assess_complexity(text)

    def select_agent_mode(
        self,
        intent: IntentType,
        complexity: TaskComplexity,
    ) -> AgentMode:
        """Select appropriate agent mode based on intent and complexity.

        Args:
            intent: Recognized intent
            complexity: Task complexity

        Returns:
            AgentMode: Recommended agent mode
        """
        # Comparison tasks always use Plan-and-Execute
        if intent == IntentType.COMPARISON:
            logger.info("agent_mode_selected", mode=AgentMode.PLAN_EXECUTE.value, reason="comparison_task")
            return AgentMode.PLAN_EXECUTE

        # Complex tasks use Plan-and-Execute
        if complexity == TaskComplexity.COMPLEX:
            logger.info("agent_mode_selected", mode=AgentMode.PLAN_EXECUTE.value, reason="complex_task")
            return AgentMode.PLAN_EXECUTE

        # Simple tasks use ReAct
        logger.info("agent_mode_selected", mode=AgentMode.REACT.value, reason="simple_task")
        return AgentMode.REACT

    def process(self, state: AgentState) -> AgentState:
        """Process user input and update state with routing decisions.

        Args:
            state: Current agent state

        Returns:
            AgentState: Updated state with intent, complexity, and agent mode
        """
        # Add user message to history
        state.add_message(MessageRole.USER, state.user_input)

        # Intent recognition
        intent = self.recognize_intent(state.user_input)
        state.intent = intent

        # Complexity assessment
        complexity = self.assess_complexity(state.user_input)
        state.complexity = complexity

        # Agent mode selection
        agent_mode = self.select_agent_mode(intent, complexity)
        state.agent_mode = agent_mode

        # Model routing
        model_provider = self.model_router.route(state)
        state.model_provider = model_provider

        logger.info(
            "routing_decision",
            intent=intent.value,
            complexity=complexity.value,
            agent_mode=agent_mode.value,
            model_provider=model_provider.value,
        )

        return state

    async def process_async(self, state: AgentState) -> AgentState:
        """Async version of process."""
        return self.process(state)


# Default router instance
router = Router()


def get_router() -> Router:
    """Get the global router instance."""
    return router
