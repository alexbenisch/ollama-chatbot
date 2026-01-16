"""RAG utilities for document processing and embeddings"""

import httpx
import chromadb
from typing import List, Dict, Any
import re
import hashlib
from datetime import datetime


class DocumentProcessor:
    """Process and chunk documents for RAG"""

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Split text into overlapping chunks.

        Args:
            text: The text to chunk
            chunk_size: Maximum size of each chunk in characters
            overlap: Number of characters to overlap between chunks

        Returns:
            List of text chunks
        """
        # Clean up text
        text = text.strip()
        text = re.sub(r'\n\s*\n', '\n\n', text)  # Normalize multiple newlines

        chunks = []
        start = 0

        while start < len(text):
            # Find the end position
            end = start + chunk_size

            # If this isn't the last chunk, try to break at a sentence or paragraph
            if end < len(text):
                # Look for paragraph break
                para_break = text.rfind('\n\n', start, end)
                if para_break != -1 and para_break > start:
                    end = para_break + 2

                # Look for sentence break
                elif text[end:end+1] not in '.!?\n':
                    # Find the last sentence-ending punctuation
                    for punct in '.!?\n':
                        last_punct = text.rfind(punct, start, end)
                        if last_punct != -1 and last_punct > start:
                            end = last_punct + 1
                            break

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            # Move to next chunk with overlap
            start = end - overlap

        return chunks

    @staticmethod
    def extract_metadata(filename: str, content: str) -> Dict[str, Any]:
        """Extract metadata from document"""
        return {
            "filename": filename,
            "char_count": len(content),
            "word_count": len(content.split()),
            "line_count": content.count('\n') + 1,
        }


class EmbeddingService:
    """Generate embeddings using Ollama"""

    def __init__(self, ollama_host: str, model: str = "nomic-embed-text"):
        self.ollama_host = ollama_host
        self.model = model

    async def get_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text.

        Args:
            text: The text to embed

        Returns:
            List of floats representing the embedding vector
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.ollama_host}/api/embeddings",
                json={
                    "model": self.model,
                    "prompt": text
                },
                timeout=30.0
            )

            if response.status_code != 200:
                raise Exception(f"Embedding request failed: {response.text}")

            result = response.json()
            return result.get("embedding", [])

    async def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        embeddings = []
        for text in texts:
            embedding = await self.get_embedding(text)
            embeddings.append(embedding)
        return embeddings


class RAGRetriever:
    """Retrieve relevant documents for a query"""

    def __init__(self, chroma_client: chromadb.HttpClient, embedding_service: EmbeddingService):
        self.chroma_client = chroma_client
        self.embedding_service = embedding_service
        self.collection = None

        # Get or create collection
        try:
            self.collection = chroma_client.get_collection(name="documents")
        except:
            self.collection = chroma_client.create_collection(
                name="documents",
                metadata={"hnsw:space": "cosine"}
            )

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant document chunks for a query.

        Args:
            query: The search query
            top_k: Number of top results to return
            similarity_threshold: Minimum similarity score (0-1)

        Returns:
            List of relevant chunks with metadata
        """
        # Generate query embedding
        query_embedding = await self.embedding_service.get_embedding(query)

        # Query ChromaDB
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"]
        )

        # Process results
        chunks = []
        if results['ids'] and len(results['ids'][0]) > 0:
            for i, doc_id in enumerate(results['ids'][0]):
                # ChromaDB returns distances, convert to similarity
                # distance = 0 means identical, distance = 2 means opposite
                # similarity = 1 - (distance / 2) for cosine distance
                distance = results['distances'][0][i]
                similarity = 1 - (distance / 2)

                # Filter by threshold
                if similarity >= similarity_threshold:
                    metadata = results['metadatas'][0][i]
                    chunks.append({
                        "chunk_id": doc_id,
                        "document_id": metadata.get("document_id"),
                        "filename": metadata.get("filename"),
                        "text": results['documents'][0][i],
                        "similarity": similarity
                    })

        return chunks

    def format_context(self, chunks: List[Dict[str, Any]]) -> str:
        """
        Format retrieved chunks into context for the LLM.

        Args:
            chunks: List of retrieved chunks

        Returns:
            Formatted context string
        """
        if not chunks:
            return ""

        context_parts = ["Hier sind relevante Informationen aus der Wissensdatenbank:\n"]

        for i, chunk in enumerate(chunks, 1):
            context_parts.append(
                f"\n[Quelle {i}: {chunk['filename']}]\n{chunk['text']}\n"
            )

        context_parts.append(
            "\nBitte beantworte die Frage basierend auf den oben genannten Informationen. "
            "Falls die Informationen keine Antwort enthalten, sage das bitte."
        )

        return "\n".join(context_parts)


async def ingest_document(
    chroma_client: chromadb.HttpClient,
    embedding_service: EmbeddingService,
    filename: str,
    content: str,
    chunk_size: int = 500,
    overlap: int = 50
) -> Dict[str, Any]:
    """
    Ingest a document into the RAG system.

    Args:
        chroma_client: ChromaDB client instance
        embedding_service: Embedding service instance
        filename: Name of the document
        content: Document content
        chunk_size: Size of text chunks
        overlap: Overlap between chunks

    Returns:
        Dictionary with ingestion results
    """
    processor = DocumentProcessor()

    # Get or create collection
    try:
        collection = chroma_client.get_collection(name="documents")
    except:
        collection = chroma_client.create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"}
        )

    # Extract metadata
    doc_metadata = processor.extract_metadata(filename, content)

    # Chunk the document
    chunks = processor.chunk_text(content, chunk_size, overlap)

    # Generate embeddings for all chunks
    embeddings = await embedding_service.get_embeddings_batch(chunks)

    # Generate document ID (hash-based for consistency)
    document_id = int(hashlib.md5(filename.encode()).hexdigest()[:8], 16)

    # Delete existing chunks for this filename (if re-uploading)
    try:
        existing = collection.get(where={"filename": filename})
        if existing['ids']:
            collection.delete(ids=existing['ids'])
    except:
        pass

    # Prepare data for ChromaDB
    ids = [f"{filename}_{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "document_id": document_id,
            "filename": filename,
            "chunk_index": i,
            "chunk_size": len(chunk),
            "created_at": datetime.now().isoformat(),
            **doc_metadata
        }
        for i, chunk in enumerate(chunks)
    ]

    # Add to ChromaDB
    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return {
        "document_id": document_id,
        "filename": filename,
        "chunks_created": len(chunks),
        "metadata": doc_metadata
    }
