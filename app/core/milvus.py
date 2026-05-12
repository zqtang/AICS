"""Milvus vector database client management.

This module provides Milvus client for RAG (Retrieval-Augmented Generation)
vector storage and similarity search.
"""

from typing import Any, Optional

from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections

from app.core.config import get_settings


class MilvusManager:
    """Manages Milvus vector database connections and operations."""

    def __init__(self):
        self._alias: str = "default"
        self._connected: bool = False

    def init(self) -> None:
        """Initialize Milvus connection."""
        settings = get_settings()
        milvus_settings = settings.milvus

        connections.connect(
            alias=self._alias,
            host=milvus_settings.host,
            port=milvus_settings.port,
            user=milvus_settings.user,
            password=milvus_settings.password,
            timeout=milvus_settings.timeout,
        )
        self._connected = True

    def close(self) -> None:
        """Close Milvus connection."""
        if self._connected:
            connections.disconnect(alias=self._alias)
            self._connected = False

    @property
    def is_connected(self) -> bool:
        """Check if connected to Milvus.

        Returns:
            bool: Connection status
        """
        return self._connected

    def get_collection(self, name: str) -> Collection:
        """Get collection by name.

        Args:
            name: Collection name

        Returns:
            Collection: Milvus collection instance
        """
        return Collection(name)

    def has_collection(self, name: str) -> bool:
        """Check if collection exists.

        Args:
            name: Collection name

        Returns:
            bool: True if collection exists
        """
        from pymilvus import utility
        return utility.has_collection(name, using=self._alias)

    def create_collection(
        self,
        name: str,
        dimension: int,
        description: str = "",
        primary_field: str = "id",
        vector_field: str = "embedding",
        index_type: str = "IVF_FLAT",
        metric_type: str = "L2",
    ) -> Collection:
        """Create a new collection with schema and index.

        Args:
            name: Collection name
            dimension: Vector dimension
            description: Collection description
            primary_field: Primary key field name
            vector_field: Vector field name
            index_type: Index type (IVF_FLAT, HNSW, etc.)
            metric_type: Distance metric (L2, IP, COSINE)

        Returns:
            Collection: Created collection
        """
        fields = [
            FieldSchema(
                name=primary_field,
                dtype=DataType.INT64,
                is_primary=True,
                auto_id=True,
            ),
            FieldSchema(
                name=vector_field,
                dtype=DataType.FLOAT_VECTOR,
                dim=dimension,
            ),
            FieldSchema(
                name="text",
                dtype=DataType.VARCHAR,
                max_length=65535,
            ),
            FieldSchema(
                name="metadata",
                dtype=DataType.VARCHAR,
                max_length=65535,
            ),
        ]

        schema = CollectionSchema(
            fields=fields,
            description=description,
        )

        collection = Collection(
            name=name,
            schema=schema,
            using=self._alias,
        )

        index_params = {
            "index_type": index_type,
            "metric_type": metric_type,
            "params": {"nlist": 128},
        }
        collection.create_index(
            field_name=vector_field,
            index_params=index_params,
        )

        collection.load()

        return collection

    def insert(
        self,
        collection_name: str,
        data: list[dict[str, Any]],
    ) -> list[int]:
        """Insert data into collection.

        Args:
            collection_name: Collection name
            data: List of records to insert

        Returns:
            list[int]: List of inserted IDs
        """
        collection = self.get_collection(collection_name)
        result = collection.insert(data)
        collection.flush()
        return result.primary_keys

    def search(
        self,
        collection_name: str,
        vectors: list[list[float]],
        vector_field: str = "embedding",
        top_k: int = 10,
        output_fields: Optional[list[str]] = None,
        filter_expr: Optional[str] = None,
    ) -> list[list[dict[str, Any]]]:
        """Search for similar vectors.

        Args:
            collection_name: Collection name
            vectors: Query vectors
            vector_field: Vector field name
            top_k: Number of results to return
            output_fields: Fields to return in results
            filter_expr: Filter expression

        Returns:
            list[list[dict]]: Search results for each query vector
        """
        collection = self.get_collection(collection_name)

        if output_fields is None:
            output_fields = ["text", "metadata"]

        search_params = {"metric_type": "L2", "params": {"nprobe": 10}}

        results = collection.search(
            data=vectors,
            anns_field=vector_field,
            param=search_params,
            limit=top_k,
            output_fields=output_fields,
            filter=filter_expr,
        )

        formatted_results = []
        for hits in results:
            formatted_results.append([
                {
                    "id": hit.id,
                    "distance": hit.distance,
                    **{field: hit.entity.get(field) for field in output_fields},
                }
                for hit in hits
            ])

        return formatted_results

    def delete(self, collection_name: str, filter_expr: str) -> None:
        """Delete entities from collection.

        Args:
            collection_name: Collection name
            filter_expr: Filter expression for deletion
        """
        collection = self.get_collection(collection_name)
        collection.delete(filter_expr)
        collection.flush()


# Global Milvus manager instance
milvus_manager = MilvusManager()
