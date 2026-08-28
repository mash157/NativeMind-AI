"""RAG (Retrieval-Augmented Generation) service.

This module provides the architecture for document-based QA.
Current implementation: simple text chunking + context injection.
Future: vector embeddings + semantic search.
"""

from typing import Optional
from .document_service import extract_pdf_text, prepare_pdf_text_context


class RAGService:
    """Retrieval-Augmented Generation service for document queries."""

    def __init__(self):
        self.doc_service = DocumentService()
        # In-memory document store for the simple implementation.
        # Replace with a vector database (e.g., ChromaDB, pgvector) for production.
        self._documents: dict[str, dict] = {}

    def index_document(self, doc_id: str, text: str, metadata: Optional[dict] = None):
        """Index a document for future retrieval."""
        chunks = self.doc_service.chunk_text(text)
        self._documents[doc_id] = {
            "text": text,
            "chunks": chunks,
            "metadata": metadata or {},
        }

    def retrieve_context(self, query: str, doc_id: Optional[str] = None, top_k: int = 3) -> str:
        """Retrieve relevant context for a query.

        Current implementation: keyword matching (simple).
        Future: vector similarity search with embeddings.
        """
        if doc_id and doc_id in self._documents:
            doc = self._documents[doc_id]
            return self.doc_service.prepare_context(doc["text"])

        # Simple keyword matching across all documents
        query_words = set(query.lower().split())
        scored_docs = []

        for did, doc in self._documents.items():
            text_lower = doc["text"].lower()
            score = sum(1 for w in query_words if w in text_lower)
            if score > 0:
                scored_docs.append((score, did))

        scored_docs.sort(reverse=True)
        context_parts = []
        total_length = 0

        for _, did in scored_docs[:top_k]:
            text = self._documents[did]["text"]
            remaining = 8000 - total_length
            if remaining <= 0:
                break
            context_parts.append(text[:remaining])
            total_length += len(text[:remaining])

        return "\n\n---\n\n".join(context_parts) if context_parts else ""

    def has_documents(self) -> bool:
        """Check if any documents are indexed."""
        return len(self._documents) > 0

    def clear(self):
        """Clear all indexed documents."""
        self._documents.clear()
