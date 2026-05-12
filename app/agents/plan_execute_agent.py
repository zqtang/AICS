"""Plan-and-Execute Agent for complex task handling.

This module implements the Plan-and-Execute pattern where:
1. First, generate a plan (sequence of steps)
2. Then, execute each step sequentially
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
    Plan,
    TaskResult,
    TaskStep,
)
from app.core.logging import get_logger


logger = get_logger(__name__)


# Plan-and-Execute prompt templates
PLAN_GENERATION_PROMPT = """You are a planning AI assistant. Given a complex task, break it down into clear, sequential steps.

Task: {task}

Generate a detailed execution plan with numbered steps. Each step should be:
- Atomic (one clear action)
- Ordered correctly (dependencies respected)
- Specific (clear input and output)

Format your response as a numbered list:
1. [Step description]
2. [Step description]
...
"""

PLAN_EXECUTION_PROMPT = """You are executing step {step_num} of {total_steps}.

Task: {task}
Plan: {plan}

Step to execute: {step_description}

Provide the result of this step execution. Be specific about what was done and what was found.
"""


STEP_SUMMARY_PROMPT = """Summarize the following execution results into a coherent response:

{results}

Create a clear, concise summary that addresses the original task.
"""


class PlanExecuteAgent:
    """Plan-and-Execute Agent for complex tasks.

    Workflow:
    1. PLAN: Generate execution plan based on task
    2. EXECUTE: Run each step sequentially
    3. SUMMARIZE: Combine results into final answer
    """

    def __init__(
        self,
        model_router: Optional[ModelRouter] = None,
        context_compressor: Optional[ContextCompressor] = None,
    ):
        self.model_router = model_router or get_model_router()
        self.context_compressor = context_compressor or get_context_compressor()

    def _parse_plan(self, llm_response: str) -> Plan:
        """Parse LLM response into a Plan object.

        Args:
            llm_response: LLM response with plan steps

        Returns:
            Plan: Parsed plan object
        """
        plan = Plan()
        lines = llm_response.strip().split("\n")

        for line in lines:
            # Match numbered steps: "1. Description" or "1) Description"
            match = re.match(r"^\s*(\d+)[\.\)]\s*(.+)", line)
            if match:
                step_num = int(match.group(1))
                description = match.group(2).strip()
                plan.add_step(description)

        logger.info("plan_generated", step_count=len(plan.steps))
        return plan

    def _execute_single_step(
        self,
        step: TaskStep,
        state: AgentState,
    ) -> str:
        """Execute a single plan step.

        Args:
            step: Step to execute
            state: Current agent state

        Returns:
            str: Step result
        """
        try:
            step.status = "executing"

            # In production, this would call actual tools based on step type
            # For now, we simulate step execution

            if "search" in step.description.lower() or "查找" in step.description:
                logger.info("executing_step", type="search", description=step.description)
                return f"Search completed: Found relevant information for '{step.description}'"

            elif "compare" in step.description.lower() or "对比" in step.description:
                logger.info("executing_step", type="compare", description=step.description)
                return f"Comparison completed for: '{step.description}'"

            elif "analyze" in step.description.lower() or "分析" in step.description:
                logger.info("executing_step", type="analyze", description=step.description)
                return f"Analysis completed: '{step.description}'"

            elif "summarize" in step.description.lower() or "总结" in step.description:
                logger.info("executing_step", type="summarize", description=step.description)
                return f"Summary generated for: '{step.description}'"

            elif "report" in step.description.lower() or "报告" in step.description:
                logger.info("executing_step", type="report", description=step.description)
                return f"Report section completed: '{step.description}'"

            else:
                logger.info("executing_step", type="general", description=step.description)
                return f"Step completed: '{step.description}'"

        except Exception as e:
            logger.error("step_execution_error", step=step.step_id, error=str(e))
            step.status = "failed"
            return f"Error executing step: {str(e)}"

    async def _generate_plan(self, state: AgentState) -> Plan:
        """Generate execution plan using LLM.

        Args:
            state: Current agent state

        Returns:
            Plan: Generated plan
        """
        # Check context compression before planning
        if self.context_compressor.should_compress(state):
            state = self.context_compressor.compress(state)

        # Build history context
        history_context = ""
        if state.messages:
            recent = state.get_recent_messages(5)
            history_context = "\n".join(
                f"{m.role.value}: {m.content[:200]}"
                for m in recent
                if m.role != MessageRole.SYSTEM
            )

        prompt = PLAN_GENERATION_PROMPT.format(
            task=state.user_input,
        )

        if history_context:
            prompt += f"\n\nRelevant history:\n{history_context}"

        logger.info("generating_plan", session_id=state.session_id)

        try:
            response = await self.model_router.invoke_llm(state, prompt)
            plan = self._parse_plan(response)
            state.plan = plan
            return plan

        except Exception as e:
            logger.error("plan_generation_error", error=str(e))
            # Fallback to simple single-step plan
            plan = Plan().add_step(state.user_input)
            state.plan = plan
            return plan

    async def _execute_plan(self, state: AgentState) -> list[str]:
        """Execute plan steps sequentially.

        Args:
            state: Current agent state

        Returns:
            list[str]: Results of each step
        """
        if not state.plan or not state.plan.steps:
            return []

        results = []

        for step in state.plan.steps:
            logger.info(
                "executing_plan_step",
                step_id=step.step_id,
                total=len(state.plan.steps),
                description=step.description[:50],
            )

            result = self._execute_single_step(step, state)
            step.result = result
            step.status = "completed" if "Error" not in result else "failed"

            results.append(result)
            state.plan_step_results.append(result)

            # Update state with progress
            state.add_message(
                MessageRole.ASSISTANT,
                f"[Step {step.step_id + 1}/{len(state.plan.steps)}] {result}",
                {"step_id": step.step_id, "plan_mode": True},
            )

        return results

    async def _summarize_results(
        self,
        state: AgentState,
        results: list[str],
    ) -> str:
        """Summarize execution results.

        Args:
            state: Current agent state
            results: Step execution results

        Returns:
            str: Final summarized response
        """
        if not results:
            return "No results to summarize."

        # If few results, just concatenate
        if len(results) <= 2:
            return "\n\n".join(results)

        prompt = STEP_SUMMARY_PROMPT.format(
            results="\n\n".join(f"[Step {i+1}] {r}" for i, r in enumerate(results)),
        )

        try:
            summary = await self.model_router.invoke_llm(state, prompt)
            return summary
        except Exception as e:
            logger.error("summarization_error", error=str(e))
            return "\n\n".join(results)

    async def execute(self, state: AgentState) -> AgentState:
        """Execute the full Plan-and-Execute workflow.

        Args:
            state: Current agent state

        Returns:
            AgentState: Updated state with result
        """
        start_time = time.perf_counter()

        logger.info(
            "plan_execute_agent_starting",
            session_id=state.session_id,
        )

        state.agent_mode = AgentMode.PLAN_EXECUTE

        # Step 1: Generate plan
        plan = await self._generate_plan(state)
        logger.info("plan_generated", steps=len(plan.steps))

        # Step 2: Execute plan
        results = await self._execute_plan(state)
        logger.info("plan_executed", steps=len(results))

        # Step 3: Summarize results
        final_answer = await self._summarize_results(state, results)

        # Update state
        state.add_message(MessageRole.ASSISTANT, final_answer)

        execution_time = (time.perf_counter() - start_time) * 1000
        state.result = TaskResult(
            success=True,
            content=final_answer,
            steps_taken=len(results),
            execution_time_ms=execution_time,
            model_used=state.model_provider.value if state.model_provider else "unknown",
            metadata={
                "plan_steps": len(plan.steps),
                "completed_steps": sum(1 for s in plan.steps if s.status == "completed"),
                "failed_steps": sum(1 for s in plan.steps if s.status == "failed"),
            },
        )

        logger.info(
            "plan_execute_agent_completed",
            steps=len(results),
            execution_time_ms=execution_time,
        )

        return state


# Default agent instance
plan_execute_agent = PlanExecuteAgent()


def get_plan_execute_agent() -> PlanExecuteAgent:
    """Get the global Plan-and-Execute agent instance."""
    return plan_execute_agent
