"""Tools module for MCP tools and external service integrations.

This module provides:
- Resilience decorators (retry, circuit breaker)
- Redis caching
- Database tools (MySQL)
- Vector search tools (Milvus)
- LangChain StructuredTool wrappers
- Parallel execution support
"""

from app.tools.cache import (
    ToolCache,
    cache_decorator,
    cache_result,
    get_tool_cache,
    invalidate_cache,
)
from app.tools.database_tools import (
    RepairOrder,
    query_repair_order,
    query_repair_orders_by_status,
    update_repair_order_status,
)
from app.tools.mcp_server import (
    get_all_tools,
    get_tool,
    get_tool_registry,
    execute_tool,
    tool_registry,
)
from app.tools.parallel_executor import (
    ExecutionStep,
    ParallelExecutor,
    ParallelExecutionResult,
    StepStatus,
    execute_parallel,
    gather_with_limit,
    get_parallel_executor,
)
from app.tools.resilience import (
    CircuitBreakerConfig,
    CircuitBreakerState,
    circuit_breaker,
    circuit_breaker_for_db,
    circuit_breaker_for_llm,
    circuit_breaker_for_vector,
    database_breaker,
    llm_breaker,
    retry_with_exponential_backoff,
    vector_breaker,
)
from app.tools.vector_tools import (
    query_policy,
    query_policy_by_category,
    get_policy_summary,
)


__all__ = [
    # Cache
    "ToolCache",
    "cache_decorator",
    "cache_result",
    "get_tool_cache",
    "invalidate_cache",
    # Database Tools
    "RepairOrder",
    "query_repair_order",
    "query_repair_orders_by_status",
    "update_repair_order_status",
    # Vector Tools
    "query_policy",
    "query_policy_by_category",
    "get_policy_summary",
    # Resilience
    "CircuitBreakerConfig",
    "CircuitBreakerState",
    "circuit_breaker",
    "circuit_breaker_for_db",
    "circuit_breaker_for_llm",
    "circuit_breaker_for_vector",
    "database_breaker",
    "llm_breaker",
    "retry_with_exponential_backoff",
    "vector_breaker",
    # MCP Server
    "get_all_tools",
    "get_tool",
    "get_tool_registry",
    "execute_tool",
    "tool_registry",
    # Parallel Execution
    "ExecutionStep",
    "ParallelExecutor",
    "ParallelExecutionResult",
    "StepStatus",
    "execute_parallel",
    "gather_with_limit",
    "get_parallel_executor",
]
