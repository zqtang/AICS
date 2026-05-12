"""Context compression for long conversation histories.

This module handles automatic compression of conversation context
when it exceeds defined thresholds.
"""

import re
from typing import Optional

from app.agents.schemas import AgentState, Message, MessageRole
from app.core.logging import get_logger


logger = get_logger(__name__)


class ContextCompressor:
    """Compresses conversation context to stay within token limits.

    Strategy:
    - Keep the most recent K messages
    - Summarize older messages using LLM
    - Maintain system instructions
    """

    def __init__(
        self,
        max_messages: int = 20,
        max_tokens: int = 4000,
        keep_recent: int = 10,
    ):
        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self.keep_recent = keep_recent

    def should_compress(self, state: AgentState) -> bool:
        """Check if context should be compressed.

        Args:
            state: Current agent state

        Returns:
            bool: True if compression is needed
        """
        needs_compression = (
            state.get_message_count() > self.max_messages or
            state.estimate_tokens() > self.max_tokens
        )

        if needs_compression:
            logger.info(
                "compression_triggered",
                message_count=state.get_message_count(),
                estimated_tokens=state.estimate_tokens(),
            )

        return needs_compression

    def compress(
        self,
        state: AgentState,
        summarizer: Optional[callable] = None,
    ) -> AgentState:
        """Compress conversation context.

        Args:
            state: Current agent state
            summarizer: Optional async function to summarize old messages

        Returns:
            AgentState: State with compressed context
        """
        if not state.messages:
            return state

        # Separate system messages and conversation
        system_messages = [m for m in state.messages if m.role == MessageRole.SYSTEM]
        conversation_messages = [m for m in state.messages if m.role != MessageRole.SYSTEM]

        # Keep recent messages
        recent = conversation_messages[-self.keep_recent:] if conversation_messages else []

        # Compress older messages
        older = conversation_messages[:-self.keep_recent] if conversation_messages else []

        if older:
            if summarizer:
                # Use LLM to summarize
                older_text = "\n".join(f"[{m.role.value}] {m.content}" for m in older)
                summary = summarizer(older_text)
                compressed_msg = Message(
                    role=MessageRole.SYSTEM,
                    content=f"[Earlier conversation summary]: {summary}",
                    metadata={"compressed": True, "original_count": len(older)},
                )
            else:
                # Simple truncation
                truncated_content = self._truncate_messages(older)
                compressed_msg = Message(
                    role=MessageRole.SYSTEM,
                    content=f"[Earlier messages truncated]: {truncated_content}",
                    metadata={"compressed": True, "original_count": len(older)},
                )

            new_messages = system_messages + [compressed_msg] + recent
        else:
            new_messages = system_messages + recent

        state.messages = new_messages
        state.compression_count += 1
        state.needs_compression = False

        logger.info(
            "compression_completed",
            original_count=len(state.messages) + len(older),
            new_count=len(state.messages),
            compression_count=state.compression_count,
        )

        return state

    def _truncate_messages(self, messages: list[Message]) -> str:
        """Create a simple text summary of old messages.

        Args:
            messages: Messages to truncate

        Returns:
            str: Truncated summary
        """
        user_msgs = [m for m in messages if m.role == MessageRole.USER]
        assistant_msgs = [m for m in messages if m.role == MessageRole.ASSISTANT]

        summary_parts = []
        if user_msgs:
            summary_parts.append(f"{len(user_msgs)} user messages")
        if assistant_msgs:
            summary_parts.append(f"{len(assistant_msgs)} assistant responses")

        return f"Previously discussed: {', '.join(summary_parts)}"

    async def compress_async(
        self,
        state: AgentState,
        summarizer: Optional[callable] = None,
    ) -> AgentState:
        """Async version of compress.

        Args:
            state: Current agent state
            summarizer: Optional async function to summarize old messages

        Returns:
            AgentState: State with compressed context
        """
        if not state.messages:
            return state

        # Separate system messages and conversation
        system_messages = [m for m in state.messages if m.role == MessageRole.SYSTEM]
        conversation_messages = [m for m in state.messages if m.role != MessageRole.SYSTEM]

        # Keep recent messages
        recent = conversation_messages[-self.keep_recent:] if conversation_messages else []

        # Compress older messages
        older = conversation_messages[:-self.keep_recent] if conversation_messages else []

        if older and summarizer:
            # Use async summarizer
            older_text = "\n".join(f"[{m.role.value}] {m.content}" for m in older)
            summary = await summarizer(older_text)
            compressed_msg = Message(
                role=MessageRole.SYSTEM,
                content=f"[Earlier conversation summary]: {summary}",
                metadata={"compressed": True, "original_count": len(older)},
            )
            new_messages = system_messages + [compressed_msg] + recent
        else:
            new_messages = system_messages + recent

        state.messages = new_messages
        state.compression_count += 1
        state.needs_compression = False

        logger.info(
            "compression_completed",
            original_count=len(state.messages) + len(older),
            new_count=len(state.messages),
        )

        return state


# Default compressor instance
context_compressor = ContextCompressor()


def get_context_compressor() -> ContextCompressor:
    """Get the global context compressor instance."""
    return context_compressor
