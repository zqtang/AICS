"""Vector database tools for Milvus queries.

This module provides query_policy tool for semantic search
in the policy/knowledge base with resilience patterns.
"""

import time
from typing import Any, Optional

from app.core.logging import get_logger
from app.core.milvus import milvus_manager
from app.tools.cache import cache_decorator
from app.tools.resilience import (
    circuit_breaker_for_vector,
    retry_with_exponential_backoff,
)


logger = get_logger(__name__)


DEFAULT_COLLECTION = "policy_documents"
DEFAULT_TOP_K = 5


async def _search_policy_internal(
    query: str,
    collection: str = DEFAULT_COLLECTION,
    top_k: int = DEFAULT_TOP_K,
) -> dict:
    """Internal function to search policy documents.

    Args:
        query: Search query text
        collection: Milvus collection name
        top_k: Number of results to return

    Returns:
        dict: Search results
    """
    if not milvus_manager.is_connected:
        logger.warning("milvus_not_connected")
        return {
            "success": False,
            "error": "Vector database not connected",
        }

    try:
        start_time = time.perf_counter()

        results = milvus_manager.search(
            collection_name=collection,
            vectors=[_generate_query_vector(query)],
            top_k=top_k,
            output_fields=["text", "metadata", "title"],
        )

        execution_time = (time.perf_counter() - start_time) * 1000

        if not results or not results[0]:
            logger.info("policy_not_found", query=query)
            return {
                "success": True,
                "data": [],
                "count": 0,
                "execution_time_ms": round(execution_time, 2),
            }

        formatted_results = []
        for hit in results[0]:
            formatted_results.append({
                "id": hit["id"],
                "score": hit["distance"],
                "text": hit.get("text", ""),
                "title": hit.get("metadata", {}).get("title", ""),
                "metadata": hit.get("metadata", {}),
            })

        logger.info(
            "policy_search_success",
            query=query[:50],
            results_count=len(formatted_results),
            execution_time_ms=round(execution_time, 2),
        )

        return {
            "success": True,
            "data": formatted_results,
            "count": len(formatted_results),
            "execution_time_ms": round(execution_time, 2),
        }

    except Exception as e:
        logger.error("policy_search_error", query=query[:50], error=str(e))
        return {
            "success": False,
            "error": f"Policy search failed: {str(e)}",
        }


def _generate_query_vector(query: str) -> list[float]:
    """Generate a query vector. In production, this would use an embedding model.

    For now, returns a placeholder. In real implementation:
    - Use OpenAI/Cohere embeddings for production
    - Use local sentence-transformers for development

    Args:
        query: Query text

    Returns:
        list[float]: Query vector
    """
    import hashlib

    query_hash = hashlib.md5(query.encode()).digest()
    vector = [float(b) / 255.0 * 2 - 1 for b in query_hash[:128]]
    while len(vector) < 128:
        vector.extend(vector[:min(len(vector), 128 - len(vector))])
    return vector[:128]


@circuit_breaker_for_vector
@retry_with_exponential_backoff(
    max_attempts=3,
    min_wait=1.0,
    max_wait=5.0,
)
@cache_decorator(ttl=600)
async def query_policy(
    keyword: str,
    collection: str = DEFAULT_COLLECTION,
    top_k: int = DEFAULT_TOP_K,
) -> dict:
    """Query policy documents by keyword.

    This tool searches the knowledge base for policy documents
    matching the given keyword using semantic similarity search.

    Args:
        keyword: Search keyword or query phrase
        collection: Milvus collection name (default: policy_documents)
        top_k: Number of results to return (default: 5)

    Returns:
        dict: Search results with relevant policy documents

    Example:
        >>> result = await query_policy("请假制度")
        >>> if result["success"]:
        ...     for doc in result["data"]:
        ...         print(doc["title"], doc["score"])
    """
    logger.info("query_policy_called", keyword=keyword, top_k=top_k)

    try:
        result = await _search_policy_internal(keyword, collection, top_k)
        return result
    except Exception as e:
        logger.error("query_policy_error", keyword=keyword, error=str(e))
        return {
            "success": False,
            "error": f"Failed to query policy: {str(e)}",
            "keyword": keyword,
        }


async def query_policy_by_category(
    category: str,
    limit: int = 10,
) -> dict:
    """Query policy documents by category.

    Args:
        category: Policy category
        limit: Maximum results

    Returns:
        dict: Query results
    """
    if not milvus_manager.is_connected:
        return {
            "success": False,
            "error": "Vector database not connected",
        }

    try:
        results = milvus_manager.search(
            collection_name=DEFAULT_COLLECTION,
            vectors=[_generate_query_vector(category)],
            top_k=limit,
            filter_expr=f'metadata["category"] == "{category}"',
            output_fields=["text", "metadata", "title"],
        )

        if not results or not results[0]:
            return {
                "success": True,
                "data": [],
                "count": 0,
            }

        formatted_results = [
            {
                "id": hit["id"],
                "score": hit["distance"],
                "text": hit.get("text", ""),
                "title": hit.get("metadata", {}).get("title", ""),
            }
            for hit in results[0]
        ]

        return {
            "success": True,
            "data": formatted_results,
            "count": len(formatted_results),
        }

    except Exception as e:
        logger.error("query_policy_by_category_error", category=category, error=str(e))
        return {
            "success": False,
            "error": f"Failed to query policy by category: {str(e)}",
        }


async def get_policy_summary(policy_ids: list[int]) -> dict:
    """Get summary of multiple policies.

    Args:
        policy_ids: List of policy IDs

    Returns:
        dict: Policy summaries
    """
    if not policy_ids:
        return {
            "success": True,
            "data": [],
        }

    try:
        collection = milvus_manager.get_collection(DEFAULT_COLLECTION)

        summaries = []
        for pid in policy_ids:
            expr = f'id == {pid}'
            results = collection.query(
                expr=expr,
                output_fields=["title", "metadata", "text"],
                limit=1,
            )

            if results:
                summaries.append({
                    "id": pid,
                    "title": results[0].get("title", ""),
                    "summary": results[0].get("metadata", {}).get("summary", ""),
                })

        return {
            "success": True,
            "data": summaries,
            "count": len(summaries),
        }

    except Exception as e:
        logger.error("get_policy_summary_error", error=str(e))
        return {
            "success": False,
            "error": f"Failed to get policy summary: {str(e)}",
        }
