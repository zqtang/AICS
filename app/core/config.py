"""Configuration management using Pydantic Settings.

This module handles all environment variables and configuration settings
for the AI Customer Service backend system.
"""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """MySQL database configuration."""

    host: str = Field(default="localhost", description="MySQL host")
    port: int = Field(default=3306, description="MySQL port")
    user: str = Field(default="root", description="MySQL user")
    password: str = Field(default="", description="MySQL password")
    database: str = Field(default="aics", description="MySQL database name")
    pool_size: int = Field(default=10, description="Connection pool size")
    max_overflow: int = Field(default=20, description="Max pool overflow")
    pool_timeout: int = Field(default=30, description="Pool timeout in seconds")
    pool_recycle: int = Field(default=3600, description="Pool recycle in seconds")

    @property
    def async_url(self) -> str:
        """Generate async MySQL connection URL."""
        return (
            f"mysql+aiomysql://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )

    model_config = SettingsConfigDict(env_prefix="DB_")


class RedisSettings(BaseSettings):
    """Redis configuration."""

    host: str = Field(default="localhost", description="Redis host")
    port: int = Field(default=6379, description="Redis port")
    password: Optional[str] = Field(default=None, description="Redis password")
    db: int = Field(default=0, description="Redis database number")
    max_connections: int = Field(default=50, description="Max connections")
    decode_responses: bool = Field(default=True, description="Decode responses")

    model_config = SettingsConfigDict(env_prefix="REDIS_")


class MilvusSettings(BaseSettings):
    """Milvus vector database configuration."""

    host: str = Field(default="localhost", description="Milvus host")
    port: int = Field(default=19530, description="Milvus port")
    user: str = Field(default="", description="Milvus user")
    password: str = Field(default="", description="Milvus password")
    timeout: int = Field(default=30, description="Connection timeout")
    pool_size: int = Field(default=10, description="Connection pool size")

    @property
    def uri(self) -> str:
        """Generate Milvus connection URI."""
        return f"http://{self.host}:{self.port}"

    model_config = SettingsConfigDict(env_prefix="MILVUS_")


class LLMSettings(BaseSettings):
    """LLM provider configuration."""

    provider: str = Field(default="openai", description="LLM provider")
    api_key: str = Field(default="", description="API key for LLM")
    base_url: Optional[str] = Field(default=None, description="Base URL for API")
    model: str = Field(default="gpt-4-turbo-preview", description="Model name")
    temperature: float = Field(default=0.7, description="Temperature for generation")
    max_tokens: int = Field(default=2000, description="Max tokens for generation")

    model_config = SettingsConfigDict(env_prefix="LLM_")


class LoggingSettings(BaseSettings):
    """Logging configuration."""

    level: str = Field(default="INFO", description="Log level")
    format_json: bool = Field(default=True, description="Use JSON format")
    trace_header: str = Field(default="X-Trace-ID", description="Trace ID header")

    model_config = SettingsConfigDict(env_prefix="LOG_")


class AppSettings(BaseSettings):
    """Main application settings."""

    app_name: str = Field(default="AI Customer Service", description="Application name")
    app_version: str = Field(default="1.0.0", description="Application version")
    debug: bool = Field(default=False, description="Debug mode")
    cors_origins: list[str] = Field(default=["*"], description="CORS origins")
    api_prefix: str = Field(default="/api/v1", description="API prefix")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


class Settings(BaseSettings):
    """Combined application settings."""

    app: AppSettings = Field(default_factory=AppSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    milvus: MilvusSettings = Field(default_factory=MilvusSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance.

    Returns:
        Settings: Application settings singleton
    """
    return Settings()
