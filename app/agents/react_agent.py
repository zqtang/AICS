"""ReAct Agent implementation with Thought-Action-Observation loop.

This module implements a simple ReAct (Reasoning + Acting) agent
for handling straightforward tasks.
"""

import re
import time
from typing import Any, Optional

from app.agents.context_compressor import ContextCompressor, get_context_compressor
from app.agents.model_router import ModelRouter, get_model_router
from app.agents.schemas import (
    AgentMode,
    AgentState,
    MessageRole,
    TaskResult,
)
from app.core.logging import get_logger


logger = get_logger(__name__)


# ReAct prompt template
REACT_SYSTEM_PROMPT = """You are a helpful AI assistant using the ReAct (Reasoning + Acting) pattern.

For each user query:
1. THINK: Analyze the query and determine what information is needed
2. ACT: Decide on an action (e.g., "search_knowledge_base", "query_database", "final_answer")
3. OBSERVE: The system will provide the result of your action

Continue this loop until you can provide a final answer.

Format your response as:
THINK: [your reasoning]
ACT: [action_name|action_input]
"""


class ReactAgent:
    """ReAct Agent for simple task execution.

    Uses Thought-Action-Observation loop:
    1. Think about what to do
    2. Take an action
    3. Observe the result
    4. Repeat or finalize
    """

    def __init__(
        self,
        model_router: Optional[ModelRouter] = None,
        context_compressor: Optional[ContextCompressor] = None,
    ):
        self.model_router = model_router or get_model_router()
        self.context_compressor = context_compressor or get_context_compressor()
        self.max_steps = 10

    def _parse_react_response(self, response: str) -> tuple[str, str]:
        """Parse LLM response into thought and action.

        Args:
            response: LLM response text

        Returns:
            tuple[str, str]: (thought, action)
        """
        thought_match = re.search(r"THINK:\s*(.+?)(?=ACT:|$)", response, re.DOTALL | re.IGNORECASE)
        action_match = re.search(r"ACT:\s*(.+?)(?=\n|$)", response, re.DOTALL | re.IGNORECASE)

        thought = thought_match.group(1).strip() if thought_match else ""
        action = action_match.group(1).strip() if action_match else "final_answer|N/A"

        return thought, action

    def _extract_final_answer(self, response: str) -> Optional[str]:
        """Extract final answer from response.

        Args:
            response: LLM response text

        Returns:
            Optional[str]: Final answer if found
        """
        patterns = [
            r"FINAL_ANSWER:\s*(.+?)(?:\n|$)",
            r"Answer:\s*(.+?)(?:\n|$)",
            r"Final:\s*(.+?)(?:\n|$)",
        ]

        for pattern in patterns:
            match = re.search(pattern, response, re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()

        return None

    def _execute_action(
        self,
        action: str,
        state: AgentState,
    ) -> str:
        """Execute an action and return observation.

        Args:
            action: Action string in format "action_name|input"
            state: Current agent state

        Returns:
            str: Observation/result
        """
        try:
            parts = action.split("|", 1)
            action_name = parts[0].strip()
            action_input = parts[1].strip() if len(parts) > 1 else ""

            # Placeholder for actual tool execution
            # In production, this would call actual tools
            if action_name == "final_answer":
                return "[END]"

            elif action_name == "search_knowledge_base":
                logger.info("executing_action", action="search_knowledge_base", input=action_input)
                return f"Found relevant information about: {action_input}"

            elif action_name == "query_database":
                logger.info("executing_action", action="query_database", input=action_input)
                return f"Database query result: {action_input}"

            elif action_name == "calculate":
                logger.info("executing_action", action="calculate", input=action_input)
                return f"Calculation result: {action_input}"

            else:
                logger.warning("unknown_action", action=action_name)
                return f"Action '{action_name}' not implemented. Please try a different approach."

        except Exception as e:
            logger.error("action_execution_error", error=str(e))
            return f"Error executing action: {str(e)}"

    def _build_context(self, state: AgentState) -> str:
        """Build context string from message history.

        Args:
            state: Current agent state

        Returns:
            str: Context string
        """
        context_parts = []

        # Add recent messages
        recent = state.get_recent_messages(5)
        for msg in recent:
            role = "User" if msg.role == MessageRole.USER else "Assistant"
            context_parts.append(f"{role}: {msg.content}")

        return "\n".join(context_parts)

    async def execute(self, state: AgentState) -> AgentState:
        """Execute ReAct loop.

        Args:
            state: Current agent state

        Returns:
            AgentState: Updated state with result
        """
        start_time = time.perf_counter()

        logger.info(
            "react_agent_starting",
            session_id=state.session_id,
            max_steps=self.max_steps,
        )

        state.agent_mode = AgentMode.REACT

        # Check context compression
        if self.context_compressor.should_compress(state):
            state = self.context_compressor.compress(state)
            state.add_message(
                MessageRole.SYSTEM,
                "Context was compressed to manage memory.",
                {"compression": True},
            )

        # Build prompt
        context = self._build_context(state)
        prompt = f"{REACT_SYSTEM_PROMPT}\n\nContext:\n{context}\n\nCurrent Query: {state.user_input}\n\nYour response:"

        # ReAct loop
        for step in range(self.max_steps):
            state.react_steps = step + 1

            # Get LLM response
            try:
                response = await self.model_router.invoke_llm(state, prompt)
            except Exception as e:
                logger.error("llm_invocation_error", error=str(e))
                state.result = TaskResult(
                    success=False,
                    error=f"LLM invocation failed: {str(e)}",
                    steps_taken=step,
                )
                return state

            # Parse response
            thought, action = self._parse_react_response(response)
            state.current_thought = thought
            state.current_action = action

            logger.info(
                "react_step",
                step=step + 1,
                thought=thought[:100],
                action=action,
            )

            # Check for final answer
            if action.startswith("final_answer") or "final_answer" in response.lower():
                final_answer = self._extract_final_answer(response)
                if not final_answer:
                    final_answer = thought

                state.add_message(MessageRole.ASSISTANT, final_answer)

                execution_time = (time.perf_counter() - start_time) * 1000
                state.result = TaskResult(
                    success=True,
                    content=final_answer,
                    steps_taken=step + 1,
                    execution_time_ms=execution_time,
                    model_used=state.model_provider.value if state.model_provider else "unknown",
                )

                logger.info("react_agent_completed", steps=step + 1, execution_time_ms=execution_time)
                return state

            # Execute action
            observation = self._execute_action(action, state)
            state.current_observation = observation

            # Update prompt for next iteration
            prompt += f"\n\nTHINK: {thought}\nACT: {action}\nOBSERVATION: {observation}"

            # Check for termination
            if observation == "[END]":
                state.add_message(MessageRole.ASSISTANT, thought)
                execution_time = (time.perf_counter() - start_time) * 1000
                state.result = TaskResult(
                    success=True,
                    content=thought,
                    steps_taken=step + 1,
                    execution_time_ms=execution_time,
                )
                return state

        # Max steps reached
        logger.warning("react_agent_max_steps_reached", steps=self.max_steps)
        state.result = TaskResult(
            success=False,
            error=f"Maximum {self.max_steps} steps reached without final answer",
            steps_taken=self.max_steps,
        )
        return state


# Default agent instance
react_agent = ReactAgent()


def get_react_agent() -> ReactAgent:
    """Get the global ReAct agent instance."""
    return react_agent
