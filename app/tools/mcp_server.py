"""MCP Server with LangChain StructuredTool definitions.

This module wraps all tools as LangChain StructuredTools
for integration with the agent system.
"""

from typing import Any, Optional

from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from app.core.logging import get_logger
from app.tools.database_tools import query_repair_order, query_repair_orders_by_status
from app.tools.vector_tools import query_policy, query_policy_by_category


logger = get_logger(__name__)


# ==================== Tool Input Schemas ====================

class QueryRepairOrderInput(BaseModel):
    """Input schema for query_repair_order tool."""

    order_id: str = Field(
        description="Repair order ID or order number to query"
    )


class QueryRepairOrdersByStatusInput(BaseModel):
    """Input schema for query_repair_orders_by_status tool."""

    status: str = Field(
        description="Order status: pending, processing, resolved, closed"
    )
    limit: int = Field(
        default=10,
        description="Maximum number of results to return",
        ge=1,
        le=100,
    )


class QueryPolicyInput(BaseModel):
    """Input schema for query_policy tool."""

    keyword: str = Field(
        description="Search keyword or query phrase for policy documents"
    )
    collection: str = Field(
        default="policy_documents",
        description="Milvus collection name"
    )
    top_k: int = Field(
        default=5,
        description="Number of results to return",
        ge=1,
        le=50,
    )


class QueryPolicyByCategoryInput(BaseModel):
    """Input schema for query_policy_by_category tool."""

    category: str = Field(
        description="Policy category to search"
    )
    limit: int = Field(
        default=10,
        description="Maximum number of results",
        ge=1,
        le=100,
    )


# ==================== LangChain StructuredTools ====================

@tool(args_schema=QueryRepairOrderInput)
def query_repair_order_tool(order_id: str) -> str:
    """Query repair/maintenance order details by order ID.

    Use this tool when the user wants to:
    - Check the status of a repair order
    - Get details about a specific maintenance request
    - Track progress of a repair task

    Args:
        order_id: The repair order ID or order number

    Returns:
        str: JSON string with order details or error message
    """
    import asyncio
    try:
        result = asyncio.get_event_loop().run_until_complete(
            query_repair_order(order_id)
        )
        return str(result)
    except Exception as e:
        logger.error("query_repair_order_tool_error", error=str(e))
        return f'{{"success": false, "error": "{str(e)}"}}'


@tool(args_schema=QueryRepairOrdersByStatusInput)
def query_repair_orders_by_status_tool(status: str, limit: int = 10) -> str:
    """Query repair orders filtered by status.

    Use this tool when the user wants to:
    - List all pending repair orders
    - Get overview of orders by status
    - Find orders matching a specific status

    Args:
        status: Order status (pending, processing, resolved, closed)
        limit: Maximum number of results

    Returns:
        str: JSON string with order list or error message
    """
    import asyncio
    try:
        result = asyncio.get_event_loop().run_until_complete(
            query_repair_orders_by_status(status, limit)
        )
        return str(result)
    except Exception as e:
        logger.error("query_repair_orders_by_status_tool_error", error=str(e))
        return f'{{"success": false, "error": "{str(e)}"}}'


@tool(args_schema=QueryPolicyInput)
def query_policy_tool(keyword: str, collection: str = "policy_documents", top_k: int = 5) -> str:
    """Search policy documents using semantic similarity.

    Use this tool when the user asks about:
    - Company policies or regulations
    - Rules and guidelines
    - Policy clauses or terms
    - Compliance requirements

    This tool uses vector similarity search to find relevant policy documents.

    Args:
        keyword: Search keyword or query phrase
        collection: Milvus collection name (default: policy_documents)
        top_k: Number of results to return

    Returns:
        str: JSON string with matching policy documents or error message
    """
    import asyncio
    try:
        result = asyncio.get_event_loop().run_until_complete(
            query_policy(keyword, collection, top_k)
        )
        return str(result)
    except Exception as e:
        logger.error("query_policy_tool_error", error=str(e))
        return f'{{"success": false, "error": "{str(e)}"}}'


@tool(args_schema=QueryPolicyByCategoryInput)
def query_policy_by_category_tool(category: str, limit: int = 10) -> str:
    """Search policy documents by category.

    Use this tool when the user wants to browse policies in a specific category.

    Args:
        category: Policy category
        limit: Maximum number of results

    Returns:
        str: JSON string with matching policies or error message
    """
    import asyncio
    try:
        result = asyncio.get_event_loop().run_until_complete(
            query_policy_by_category(category, limit)
        )
        return str(result)
    except Exception as e:
        logger.error("query_policy_by_category_tool_error", error=str(e))
        return f'{{"success": false, "error": "{str(e)}"}}'


# ==================== Tool Registry ====================

class ToolRegistry:
    """Registry for all available tools."""

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}
        self._register_default_tools()

    def _register_default_tools(self) -> None:
        """Register all default tools."""
        self.register(query_repair_order_tool)
        self.register(query_repair_orders_by_status_tool)
        self.register(query_policy_tool)
        self.register(query_policy_by_category_tool)

    def register(self, tool: BaseTool) -> None:
        """Register a tool.

        Args:
            tool: LangChain BaseTool instance
        """
        self._tools[tool.name] = tool
        logger.info("tool_registered", name=tool.name, description=tool.description[:50])

    def unregister(self, name: str) -> bool:
        """Unregister a tool.

        Args:
            name: Tool name

        Returns:
            bool: True if tool was removed
        """
        if name in self._tools:
            del self._tools[name]
            return True
        return False

    def get(self, name: str) -> Optional[BaseTool]:
        """Get a tool by name.

        Args:
            name: Tool name

        Returns:
            Optional[BaseTool]: Tool instance or None
        """
        return self._tools.get(name)

    def get_all(self) -> list[BaseTool]:
        """Get all registered tools.

        Returns:
            list[BaseTool]: List of all tools
        """
        return list(self._tools.values())

    def get_by_category(self, category: str) -> list[BaseTool]:
        """Get tools by category.

        Args:
            category: Tool category

        Returns:
            list[BaseTool]: Tools in the category
        """
        category_tools = []
        for tool in self._tools.values():
            if category in tool.name:
                category_tools.append(tool)
        return category_tools

    def list_names(self) -> list[str]:
        """List all tool names.

        Returns:
            list[str]: Tool names
        """
        return list(self._tools.keys())


# Global tool registry
tool_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry instance."""
    return tool_registry


def get_all_tools() -> list[BaseTool]:
    """Get all registered LangChain tools.

    Returns:
        list[BaseTool]: All tools
    """
    return tool_registry.get_all()


def get_tool(name: str) -> Optional[BaseTool]:
    """Get a tool by name.

    Args:
        name: Tool name

    Returns:
        Optional[BaseTool]: Tool or None
    """
    return tool_registry.get(name)


# ==================== Tool Execution Helpers ====================

async def execute_tool(tool_name: str, input_data: dict) -> dict:
    """Execute a tool by name with input data.

    Args:
        tool_name: Name of the tool to execute
        input_data: Tool input parameters

    Returns:
        dict: Tool execution result
    """
    tool = tool_registry.get(tool_name)
    if not tool:
        return {
            "success": False,
            "error": f"Tool '{tool_name}' not found",
        }

    try:
        result = await tool.ainvoke(input_data)
        return {
            "success": True,
            "result": result,
            "tool": tool_name,
        }
    except Exception as e:
        logger.error("tool_execution_error", tool=tool_name, error=str(e))
        return {
            "success": False,
            "error": str(e),
            "tool": tool_name,
        }
