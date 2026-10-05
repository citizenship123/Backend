"""
Citation records and the numbered source block given to the model.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

PREVIEW_LENGTH = 200


@dataclass
class Citation:
    """A reference from generated content back to the chunk it came from."""

    index: int  # Citation number [1], [2], etc.
    document_id: int
    chunk_id: Optional[int] = None
    page_number: Optional[int] = None
    content_preview: Optional[str] = None
    confidence: float = 1.0


def format_citations_for_prompt(
    retrieved_chunks: List[Dict[str, Any]],
    include_full_content: bool = True,
) -> str:
    """
    Format retrieved chunks for inclusion in a prompt, each under a [n] marker
    the model can cite.

    Args:
        retrieved_chunks: List of retrieved chunk dictionaries
        include_full_content: Whether to include full content or just a preview
    """
    formatted_parts = []

    for index, chunk in enumerate(retrieved_chunks, 1):
        content = chunk.get("content", "")
        if not include_full_content:
            content = content[:PREVIEW_LENGTH] + "..."

        source_info = f"[{index}]"
        if chunk.get("document_title"):
            source_info += f" Source: {chunk['document_title']}"
        if chunk.get("page_number"):
            source_info += f", p. {chunk['page_number']}"
        if chunk.get("section_title"):
            source_info += f" - {chunk['section_title']}"

        formatted_parts.append(f"{source_info}\n{content}")

    return "\n\n---\n\n".join(formatted_parts)
