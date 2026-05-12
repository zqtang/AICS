"""Parallel executor for independent task steps.

This module provides parallel execution support for Plan-and-Execute
mode when steps have no dependencies.
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from enum import Enum

from app.core.logging import get_logger


logger = get_logger(__name__)


class StepStatus(Enum):
    """Step execution status."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ExecutionStep:
    """Represents a single execution step."""

    step_id: str
    description: str
    func: Callable[..., Any]
    args: tuple = field(default_factory=tuple)
    kwargs: dict = field(default_factory=dict)
    dependencies: list[str] = field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    result: Any = None
    error: Optional[str] = None
    execution_time_ms: float = 0.0

    def can_execute(self, completed_steps: set[str]) -> bool:
        """Check if step can be executed (all dependencies completed).

        Args:
            completed_steps: Set of completed step IDs

        Returns:
            bool: True if ready to execute
        """
        return all(dep in completed_steps for dep in self.dependencies)


@dataclass
class ParallelExecutionResult:
    """Result of parallel execution."""

    total_steps: int
    completed: int
    failed: int
    results: dict[str, Any]
    execution_time_ms: float
    errors: dict[str, str]


class ParallelExecutor:
    """Executor for parallel step execution.

    Features:
    - Automatic dependency analysis
    - Parallel execution of independent steps
    - Progress tracking
    - Error handling and partial failure support
    """

    def __init__(
        self,
        max_concurrency: int = 5,
        fail_fast: bool = False,
    ):
        self.max_concurrency = max_concurrency
        self.fail_fast = fail_fast
        self._semaphore: Optional[asyncio.Semaphore] = None
        self._completed: set[str] = set()
        self._running: set[str] = set()
        self._results: dict[str, Any] = {}
        self._errors: dict[str, str] = {}

    async def execute_step(self, step: ExecutionStep) -> Any:
        """Execute a single step.

        Args:
            step: Step to execute

        Returns:
            Any: Step result
        """
        import time
        start_time = time.perf_counter()

        step.status = StepStatus.RUNNING
        self._running.add(step.step_id)

        logger.info(
            "parallel_executor_step_start",
            step_id=step.step_id,
            description=step.description[:50],
        )

        try:
            if asyncio.iscoroutinefunction(step.func):
                result = await step.func(*step.args, **step.kwargs)
            else:
                result = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: step.func(*step.args, **step.kwargs)
                )

            step.status = StepStatus.COMPLETED
            step.result = result
            self._results[step.step_id] = result
            self._completed.add(step.step_id)

            step.execution_time_ms = (time.perf_counter() - start_time) * 1000

            logger.info(
                "parallel_executor_step_complete",
                step_id=step.step_id,
                execution_time_ms=round(step.execution_time_ms, 2),
            )

            return result

        except Exception as e:
            step.status = StepStatus.FAILED
            step.error = str(e)
            self._errors[step.step_id] = str(e)

            step.execution_time_ms = (time.perf_counter() - start_time) * 1000

            logger.error(
                "parallel_executor_step_failed",
                step_id=step.step_id,
                error=str(e),
                execution_time_ms=round(step.execution_time_ms, 2),
            )

            if self.fail_fast:
                raise

            return None

        finally:
            self._running.discard(step.step_id)

    async def execute_steps_parallel(
        self,
        steps: list[ExecutionStep],
    ) -> ParallelExecutionResult:
        """Execute steps in parallel where possible.

        Args:
            steps: List of execution steps

        Returns:
            ParallelExecutionResult: Execution results
        """
        import time
        start_time = time.perf_counter()

        self._semaphore = asyncio.Semaphore(self.max_concurrency)
        self._completed = set()
        self._running = set()
        self._results = {}
        self._errors = {}

        pending = list(steps)
        tasks: list[asyncio.Task] = []

        logger.info("parallel_executor_start", total_steps=len(steps))

        while pending or tasks:
            ready_steps = [s for s in pending if s.can_execute(self._completed)]

            for step in ready_steps:
                if self.fail_fast and self._errors:
                    break

                pending.remove(step)

                async def execute_with_semaphore(step: ExecutionStep) -> None:
                    async with self._semaphore:
                        await self.execute_step(step)

                task = asyncio.create_task(execute_with_semaphore(step))
                tasks.append(task)

            if ready_steps:
                await asyncio.gather(*tasks, return_exceptions=True)
                tasks = []
            elif pending:
                await asyncio.sleep(0.01)

        execution_time_ms = (time.perf_counter() - start_time) * 1000

        completed_count = sum(1 for s in steps if s.status == StepStatus.COMPLETED)
        failed_count = sum(1 for s in steps if s.status == StepStatus.FAILED)

        result = ParallelExecutionResult(
            total_steps=len(steps),
            completed=completed_count,
            failed=failed_count,
            results=self._results,
            execution_time_ms=execution_time_ms,
            errors=self._errors,
        )

        logger.info(
            "parallel_executor_complete",
            total=len(steps),
            completed=completed_count,
            failed=failed_count,
            execution_time_ms=round(execution_time_ms, 2),
        )

        return result

    async def execute_sequential(
        self,
        steps: list[ExecutionStep],
    ) -> ParallelExecutionResult:
        """Execute steps sequentially.

        Args:
            steps: List of execution steps

        Returns:
            ParallelExecutionResult: Execution results
        """
        import time
        start_time = time.perf_counter()

        self._results = {}
        self._errors = {}

        for step in steps:
            if self._errors and self.fail_fast:
                break

            try:
                await self.execute_step(step)
            except Exception as e:
                logger.error("sequential_step_error", step_id=step.step_id, error=str(e))
                if self.fail_fast:
                    raise

        execution_time_ms = (time.perf_counter() - start_time) * 1000

        completed_count = sum(1 for s in steps if s.status == StepStatus.COMPLETED)
        failed_count = sum(1 for s in steps if s.status == StepStatus.FAILED)

        return ParallelExecutionResult(
            total_steps=len(steps),
            completed=completed_count,
            failed=failed_count,
            results=self._results,
            execution_time_ms=execution_time_ms,
            errors=self._errors,
        )


# Convenience functions

async def execute_parallel(
    steps: list[tuple[str, str, Callable]],
    max_concurrency: int = 5,
) -> dict[str, Any]:
    """Execute multiple functions in parallel.

    Args:
        steps: List of (step_id, description, func) tuples
        max_concurrency: Maximum concurrent executions

    Returns:
        dict[str, Any]: Results by step_id
    """
    execution_steps = [
        ExecutionStep(
            step_id=step_id,
            description=desc,
            func=func,
        )
        for step_id, desc, func in steps
    ]

    executor = ParallelExecutor(max_concurrency=max_concurrency)
    result = await executor.execute_steps_parallel(execution_steps)

    return result.results


async def gather_with_limit(
    *coros,
    limit: int = 5,
) -> list[Any]:
    """Execute coroutines with concurrency limit.

    Args:
        *coros: Coroutine functions to execute
        limit: Maximum concurrent executions

    Returns:
        list[Any]: Results in order
    """
    semaphore = asyncio.Semaphore(limit)

    async def with_semaphore(coro):
        async with semaphore:
            return await coro

    return await asyncio.gather(*[with_semaphore(c) for c in coros])


# Global executor instance
parallel_executor = ParallelExecutor()


def get_parallel_executor() -> ParallelExecutor:
    """Get the global parallel executor instance."""
    return parallel_executor
