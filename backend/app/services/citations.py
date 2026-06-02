"""
Citation management service for accurate source attribution.
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from ..models.document import Document


@dataclass
class Citation:
    """Represents a citation to a source document."""

    index: int  # Citation number [1], [2], etc.
    document_id: int
    document_title: Optional[str] = None
    chunk_id: Optional[int] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    content_preview: Optional[str] = None
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "document_id": self.document_id,
            "document_title": self.document_title,
            "chunk_id": self.chunk_id,
            "page_number": self.page_number,
            "section_title": self.section_title,
            "content_preview": self.content_preview,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "confidence": self.confidence,
            "metadata": self.metadata,
        }


@dataclass
class CitationContext:
    """Context for citation management in a response."""

    citations: List[Citation]
    response_text: str
    citation_map: Dict[int, Citation]  # Maps citation index to citation


class CitationManager:
    """Manages citation creation, validation, and formatting."""

    def __init__(self):
        self.citation_pattern = re.compile(r'\[(\d+)\]')
        self.max_preview_length = 200

    def create_citations(
        self,
        retrieved_chunks: List[Dict[str, Any]],
    ) -> List[Citation]:
        """
        Create citation objects from retrieved chunks.

        Args:
            retrieved_chunks: List of retrieved chunk dictionaries

        Returns:
            List of Citation objects
        """
        citations = []
        seen_document_chunks: Set[Tuple[int, int]] = set()

        for i, chunk in enumerate(retrieved_chunks, 1):
            # Create unique key to avoid duplicate citations
            doc_chunk_key = (chunk.get("document_id"), chunk.get("chunk_id"))
            if doc_chunk_key in seen_document_chunks:
                continue
            seen_document_chunks.add(doc_chunk_key)

            # Extract content preview
            content = chunk.get("content", "")
            preview = content[:self.max_preview_length]
            if len(content) > self.max_preview_length:
                preview += "..."

            citation = Citation(
                index=i,
                document_id=chunk.get("document_id"),
                document_title=chunk.get("document_title"),
                chunk_id=chunk.get("chunk_id") or chunk.get("id"),
                page_number=chunk.get("page_number"),
                section_title=chunk.get("section_title"),
                content_preview=preview,
                start_char=chunk.get("start_char"),
                end_char=chunk.get("end_char"),
                confidence=chunk.get("score", 1.0),
                metadata={
                    "score": chunk.get("score"),
                    "language": chunk.get("language"),
                },
            )
            citations.append(citation)

        return citations

    def extract_citations_from_response(
        self,
        response_text: str,
        available_citations: List[Citation],
    ) -> CitationContext:
        """
        Extract and validate citations from LLM response.

        Args:
            response_text: The LLM-generated response text
            available_citations: Citations that were provided to the LLM

        Returns:
            CitationContext with validated citations
        """
        # Find all citation markers in text
        matches = self.citation_pattern.findall(response_text)
        cited_indices = [int(m) for m in matches]

        # Create citation map for validation
        citation_map = {c.index: c for c in available_citations}

        # Validate citations
        valid_citations = []
        invalid_indices = []

        for idx in cited_indices:
            if idx in citation_map:
                if citation_map[idx] not in valid_citations:
                    valid_citations.append(citation_map[idx])
            else:
                invalid_indices.append(idx)

        # Remove invalid citation markers from text if any
        cleaned_text = response_text
        if invalid_indices:
            for idx in invalid_indices:
                # Remove invalid citation markers
                cleaned_text = re.sub(
                    f'\\[{idx}\\]',
                    '',
                    cleaned_text,
                )

        return CitationContext(
            citations=valid_citations,
            response_text=cleaned_text,
            citation_map=citation_map,
        )

    def format_citations_for_prompt(
        self,
        retrieved_chunks: List[Dict[str, Any]],
        include_full_content: bool = True,
    ) -> str:
        """
        Format retrieved chunks for inclusion in the prompt with citation markers.

        Args:
            retrieved_chunks: List of retrieved chunk dictionaries
            include_full_content: Whether to include full content or just preview

        Returns:
            Formatted string with citation markers
        """
        formatted_parts = []

        for i, chunk in enumerate(retrieved_chunks, 1):
            content = chunk.get("content", "")
            if not include_full_content:
                content = content[:self.max_preview_length] + "..."

            # Build source information
            source_info = f"[{i}]"
            if chunk.get("document_title"):
                source_info += f" Source: {chunk['document_title']}"
            if chunk.get("page_number"):
                source_info += f", p. {chunk['page_number']}"
            if chunk.get("section_title"):
                source_info += f" - {chunk['section_title']}"

            formatted_parts.append(f"{source_info}\n{content}")

        return "\n\n---\n\n".join(formatted_parts)

    def generate_citation_summary(
        self,
        citations: List[Citation],
    ) -> str:
        """
        Generate a summary of citations for display.

        Args:
            citations: List of citations

        Returns:
            Formatted summary string
        """
        if not citations:
            return "No sources cited."

        summary_parts = []
        for citation in citations:
            parts = [f"[{citation.index}]"]
            if citation.document_title:
                parts.append(citation.document_title)
            if citation.page_number:
                parts.append(f"p. {citation.page_number}")
            if citation.section_title:
                parts.append(citation.section_title)

            summary_parts.append(" ".join(parts))

        return "\n".join(summary_parts)

    def validate_citation_accuracy(
        self,
        response_text: str,
        citations: List[Citation],
        threshold: float = 0.7,
    ) -> Tuple[bool, List[str]]:
        """
        Validate that citations in the response are accurate.

        Args:
            response_text: The response text with citations
            citations: List of citations used
            threshold: Minimum confidence threshold

        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues = []

        # Check that all citations in text exist in provided citations
        cited_indices = set(int(m) for m in self.citation_pattern.findall(response_text))
        available_indices = set(c.index for c in citations)

        missing_citations = cited_indices - available_indices
        if missing_citations:
            issues.append(f"Citations not in source list: {missing_citations}")

        # Check citation confidence
        low_confidence = [c for c in citations if c.confidence < threshold]
        if low_confidence:
            issues.append(
                f"Low confidence citations: {[c.index for c in low_confidence]}"
            )

        # Check for citation clustering (too many citations in one place)
        citation_density = len(cited_indices) / max(len(response_text.split()), 1)
        if citation_density > 0.3:  # More than 30% of sentences have citations
            issues.append("High citation density - may indicate over-citation")

        return len(issues) == 0, issues

    def merge_citations(
        self,
        new_citations: List[Citation],
        existing_citations: List[Citation],
    ) -> List[Citation]:
        """
        Merge new citations with existing ones, avoiding duplicates.

        Args:
            new_citations: New citations to add
            existing_citations: Existing citations

        Returns:
            Merged citation list with renumbered indices
        """
        # Track unique citations by document_id and chunk_id
        seen = {}
        merged = []

        # Add existing citations first
        for citation in existing_citations:
            key = (citation.document_id, citation.chunk_id)
            if key not in seen:
                seen[key] = citation
                merged.append(citation)

        # Add new citations
        for citation in new_citations:
            key = (citation.document_id, citation.chunk_id)
            if key not in seen:
                seen[key] = citation
                merged.append(citation)

        # Renumber citations
        for i, citation in enumerate(merged, 1):
            citation.index = i

        return merged


class CitationRenderer:
    """Renders citations in various formats for UI display."""

    def render_inline(
        self,
        response_text: str,
        citations: List[Citation],
        format: str = "numbered",
    ) -> str:
        """
        Render citations inline with the response text.

        Args:
            response_text: Response text with citation markers
            citations: List of citations
            format: Citation format (numbered, author-date, etc.)

        Returns:
            Formatted text with rendered citations
        """
        if format == "numbered":
            return response_text  # Already in numbered format

        # For other formats, would need to replace [1] with formatted citation
        # This is a simplified implementation
        return response_text

    def render_sidebar(
        self,
        citations: List[Citation],
        include_content: bool = True,
    ) -> Dict[str, Any]:
        """
        Render citations for sidebar display.

        Args:
            citations: List of citations
            include_content: Whether to include content previews

        Returns:
            Dictionary with sidebar data
        """
        sidebar_data = {
            "citations": [],
            "total_sources": len(citations),
            "documents": {},
        }

        # Group by document
        document_map = {}
        for citation in citations:
            doc_id = citation.document_id
            if doc_id not in document_map:
                document_map[doc_id] = {
                    "title": citation.document_title or f"Document {doc_id}",
                    "citations": [],
                }
            document_map[doc_id]["citations"].append(citation)

        sidebar_data["documents"] = document_map

        if include_content:
            sidebar_data["citation_details"] = [c.to_dict() for c in citations]

        return sidebar_data

    def render_export(
        self,
        response_text: str,
        citations: List[Citation],
        format: str = "markdown",
    ) -> str:
        """
        Render response with citations for export.

        Args:
            response_text: Response text
            citations: List of citations
            format: Export format (markdown, html, plain)

        Returns:
            Formatted export string
        """
        if format == "markdown":
            return self._render_markdown(response_text, citations)
        elif format == "html":
            return self._render_html(response_text, citations)
        else:
            return response_text + "\n\n" + self.generate_citation_summary(citations)

    def _render_markdown(
        self,
        response_text: str,
        citations: List[Citation],
    ) -> str:
        """Render in Markdown format with citation links."""
        # Add citation links at the end
        citations_section = "\n\n## Sources\n\n"
        for citation in citations:
            citations_section += f"{citation.index}. "
            if citation.document_title:
                citations_section += f"**{citation.document_title}**"
            if citation.page_number:
                citations_section += f", p. {citation.page_number}"
            citations_section += "\n"

        return response_text + citations_section

    def _render_html(
        self,
        response_text: str,
        citations: List[Citation],
    ) -> str:
        """Render in HTML format with citation tooltips."""
        # Replace [1] with <sup><a href="#cite1">[1]</a></sup>
        html_text = response_text
        for citation in citations:
            html_text = html_text.replace(
                f"[{citation.index}]",
                f'<sup><a href="#cite{citation.index}" class="citation">[{citation.index}]</a></sup>',
            )

        # Add citations section
        citations_html = '<div class="citations"><h3>Sources</h3><ol>'
        for citation in citations:
            citations_html += f'<li id="cite{citation.index}">'
            if citation.document_title:
                citations_html += f"<strong>{citation.document_title}</strong>"
            if citation.page_number:
                citations_html += f", p. {citation.page_number}"
            if citation.content_preview:
                citations_html += f"<br><small>{citation.content_preview}</small>"
            citations_html += "</li>"
        citations_html += "</ol></div>"

        return html_text + citations_html


# Singleton instances
citation_manager = CitationManager()
citation_renderer = CitationRenderer()


def get_citation_manager() -> CitationManager:
    """Get citation manager instance."""
    return citation_manager


def get_citation_renderer() -> CitationRenderer:
    """Get citation renderer instance."""
    return citation_renderer