from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from pydantic_settings import BaseSettings
import httpx
import chromadb
import secrets
from contextlib import asynccontextmanager
from typing import Optional, List
import aiofiles
from datetime import datetime

from rag_utils import (
    EmbeddingService,
    RAGRetriever,
    ingest_document
)


class Settings(BaseSettings):
    chromadb_host: str = "http://localhost:8000"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    secret_key: str = "changeme"
    auth_username: str = "chatbot"
    auth_password: str = "changeme"

    class Config:
        env_file = ".env"


settings = Settings()

# Security
security = HTTPBasic()


def verify_credentials(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    """Verify Basic Auth credentials"""
    correct_username = secrets.compare_digest(
        credentials.username.encode("utf8"),
        settings.auth_username.encode("utf8")
    )
    correct_password = secrets.compare_digest(
        credentials.password.encode("utf8"),
        settings.auth_password.encode("utf8")
    )

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=401,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    return credentials.username

# ChromaDB client
chroma_client = None
embedding_service = None
rag_retriever = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global chroma_client, embedding_service, rag_retriever
    try:
        # Initialize ChromaDB client
        host = settings.chromadb_host.replace("http://", "").replace("https://", "").split(":")[0]
        port = int(settings.chromadb_host.split(":")[-1])
        chroma_client = chromadb.HttpClient(host=host, port=port)

        # Initialize or get collection
        try:
            collection = chroma_client.get_collection(name="documents")
            print("Connected to existing 'documents' collection")
        except:
            collection = chroma_client.create_collection(
                name="documents",
                metadata={"hnsw:space": "cosine"}
            )
            print("Created new 'documents' collection")

        # Initialize embedding service
        embedding_service = EmbeddingService(
            ollama_host=settings.ollama_host,
            model="nomic-embed-text"
        )

        # Initialize RAG retriever
        rag_retriever = RAGRetriever(chroma_client, embedding_service)

        print("ChromaDB connected and RAG system initialized")
    except Exception as e:
        print(f"Startup failed: {e}")
        chroma_client = None

    yield

    # Shutdown (ChromaDB client doesn't need explicit closing)
    pass


app = FastAPI(
    title="Chatbot API",
    description="Local LLM Chatbot with Ollama",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    system_prompt: Optional[str] = None  # Will use strict RAG prompt if None
    use_rag: bool = True  # Enable RAG by default
    top_k: int = 5  # Number of relevant chunks to retrieve
    strict_mode: bool = True  # Only answer based on documents


class ChatResponse(BaseModel):
    response: str
    model: str
    sources: Optional[List[dict]] = None  # Sources used for RAG


class HealthResponse(BaseModel):
    status: str
    database: str
    ollama: str


class DocumentUploadResponse(BaseModel):
    success: bool
    message: str
    document_id: Optional[int] = None
    chunks_created: Optional[int] = None


class DocumentInfo(BaseModel):
    id: int
    filename: str
    created_at: str
    metadata: Optional[dict] = None


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check health of all services"""
    db_status = "unhealthy"
    ollama_status = "unhealthy"

    # Check ChromaDB
    if chroma_client:
        try:
            chroma_client.heartbeat()
            db_status = "healthy"
        except Exception:
            pass

    # Check Ollama
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{settings.ollama_host}/api/tags", timeout=5.0)
            if response.status_code == 200:
                ollama_status = "healthy"
    except Exception:
        pass

    overall = "healthy" if db_status == "healthy" and ollama_status == "healthy" else "degraded"

    return HealthResponse(
        status=overall,
        database=db_status,
        ollama=ollama_status
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, username: str = Depends(verify_credentials)):
    """Send a message to the chatbot with optional RAG"""

    sources = []
    prompt = request.message
    system_prompt = request.system_prompt

    # Retrieve relevant context if RAG is enabled
    if request.use_rag and rag_retriever:
        try:
            # Retrieve relevant chunks
            relevant_chunks = await rag_retriever.retrieve(
                query=request.message,
                top_k=request.top_k,
                similarity_threshold=0.7
            )

            if relevant_chunks:
                # Format context for the LLM
                context = rag_retriever.format_context(relevant_chunks)

                # Use strict RAG system prompt if strict_mode is enabled and no custom prompt
                if request.strict_mode and not request.system_prompt:
                    system_prompt = """Du bist ein hilfreicher Assistent, der NUR Fragen basierend auf den bereitgestellten Dokumenten beantwortet.

WICHTIGE REGELN:
- Beantworte NUR Fragen, die sich auf die bereitgestellten Dokumente beziehen
- Wenn eine Frage nicht mit den Dokumenten zusammenhängt, antworte: "Diese Frage kann ich nicht beantworten, da sie sich nicht auf die bereitgestellten Dokumente bezieht."
- Erfinde KEINE Informationen, die nicht in den Dokumenten stehen
- Wenn du dir nicht sicher bist, sage das ehrlich
- Zitiere oder referenziere die Dokumente wenn möglich

Beantworte die folgende Frage basierend ausschließlich auf den bereitgestellten Informationen."""

                prompt = f"{context}\n\nQuestion: {request.message}"

                # Store sources for response
                sources = [
                    {
                        "filename": chunk["filename"],
                        "similarity": chunk["similarity"],
                        "text_preview": chunk["text"][:200] + "..." if len(chunk["text"]) > 200 else chunk["text"]
                    }
                    for chunk in relevant_chunks
                ]
            elif request.strict_mode:
                # No relevant documents found in strict mode
                return ChatResponse(
                    response="Zu dieser Frage finde ich keine relevanten Informationen in den verfügbaren Dokumenten. Bitte stellen Sie eine Frage zu den bereitgestellten Inhalten.",
                    model=settings.ollama_model,
                    sources=None
                )
        except Exception as e:
            print(f"RAG retrieval failed: {e}")
            if request.strict_mode:
                return ChatResponse(
                    response="Es gab ein Problem beim Durchsuchen der Dokumente. Bitte versuchen Sie es später erneut.",
                    model=settings.ollama_model,
                    sources=None
                )
            # Continue without RAG if retrieval fails in non-strict mode

    # If no system prompt set and not using RAG, use default (German)
    if not system_prompt:
        system_prompt = "Du bist ein hilfreicher Assistent. Antworte immer auf Deutsch."

    # Call Ollama API
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.ollama_host}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "system": system_prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3 if request.strict_mode else 0.7  # Lower temp for factual answers
                    }
                },
                timeout=120.0
            )

            if response.status_code != 200:
                raise HTTPException(status_code=502, detail="Ollama request failed")

            result = response.json()
            assistant_message = result.get("response", "")

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Ollama timeout")
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Ollama error: {str(e)}")

    return ChatResponse(
        response=assistant_message,
        model=settings.ollama_model,
        sources=sources if sources else None
    )


@app.post("/documents/upload", response_model=DocumentUploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    username: str = Depends(verify_credentials)
):
    """Upload a text or markdown document for RAG"""

    # Check file type
    if not file.filename.endswith(('.txt', '.md', '.markdown')):
        raise HTTPException(
            status_code=400,
            detail="Only .txt and .md files are supported"
        )

    # Read file content
    try:
        content = await file.read()
        text_content = content.decode('utf-8')
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {str(e)}")

    # Ingest document
    try:
        result = await ingest_document(
            chroma_client=chroma_client,
            embedding_service=embedding_service,
            filename=file.filename,
            content=text_content
        )

        return DocumentUploadResponse(
            success=True,
            message=f"Document '{file.filename}' uploaded successfully",
            document_id=result["document_id"],
            chunks_created=result["chunks_created"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to ingest document: {str(e)}")


@app.post("/documents/upload-csv")
async def upload_csv(
    file: UploadFile = File(...),
    question_column: str = Form("question"),
    answer_column: str = Form("answer"),
    username: str = Depends(verify_credentials)
):
    """Upload a CSV file with Q&A pairs for RAG"""
    import csv
    import io

    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Only .csv files are supported")

    try:
        content = await file.read()
        text_content = content.decode('utf-8')

        # Parse CSV
        csv_reader = csv.DictReader(io.StringIO(text_content))
        documents_created = 0

        for i, row in enumerate(csv_reader):
            if question_column not in row or answer_column not in row:
                continue

            question = row[question_column].strip()
            answer = row[answer_column].strip()

            if not question or not answer:
                continue

            # Create a document from Q&A pair
            doc_content = f"Question: {question}\n\nAnswer: {answer}"
            # Use original CSV filename + row number for tracking
            doc_filename = f"{file.filename}_row{i+1}"

            try:
                await ingest_document(
                    chroma_client=chroma_client,
                    embedding_service=embedding_service,
                    filename=doc_filename,
                    content=doc_content,
                    chunk_size=10000,  # Don't split Q&A pairs
                    overlap=0
                )
                documents_created += 1
            except Exception as e:
                print(f"Failed to ingest FAQ {i+1}: {e}")
                continue

        return {
            "success": True,
            "message": f"Imported {documents_created} Q&A pairs from CSV",
            "documents_created": documents_created
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process CSV: {str(e)}")


@app.get("/documents", response_model=List[DocumentInfo])
async def list_documents(username: str = Depends(verify_credentials)):
    """List all uploaded documents"""
    if not chroma_client:
        raise HTTPException(status_code=503, detail="ChromaDB unavailable")

    try:
        collection = chroma_client.get_collection(name="documents")
        results = collection.get(include=["metadatas"])

        # Group by filename to get unique documents
        documents_dict = {}
        for i, chunk_id in enumerate(results['ids']):
            metadata = results['metadatas'][i]
            filename = metadata.get("filename")

            if filename not in documents_dict:
                documents_dict[filename] = {
                    "id": metadata.get("document_id"),
                    "filename": filename,
                    "created_at": metadata.get("created_at"),
                    "metadata": {
                        k: v for k, v in metadata.items()
                        if k in ["char_count", "word_count", "line_count"]
                    }
                }

        return [
            DocumentInfo(**doc_data)
            for doc_data in documents_dict.values()
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {str(e)}")


@app.get("/documents/{document_id}")
async def get_document(document_id: int, username: str = Depends(verify_credentials)):
    """Get a specific document by ID"""
    if not chroma_client:
        raise HTTPException(status_code=503, detail="ChromaDB unavailable")

    try:
        collection = chroma_client.get_collection(name="documents")
        results = collection.get(
            where={"document_id": document_id},
            include=["documents", "metadatas"]
        )

        if not results['ids']:
            raise HTTPException(status_code=404, detail="Document not found")

        # Reconstruct document from chunks
        chunks_data = [
            (results['metadatas'][i].get("chunk_index", 0), results['documents'][i])
            for i in range(len(results['ids']))
        ]
        chunks_data.sort(key=lambda x: x[0])  # Sort by chunk_index

        content = "\n".join(chunk[1] for chunk in chunks_data)
        metadata = results['metadatas'][0]

        return {
            "id": document_id,
            "filename": metadata.get("filename"),
            "content": content,
            "created_at": metadata.get("created_at"),
            "metadata": {
                k: v for k, v in metadata.items()
                if k in ["char_count", "word_count", "line_count"]
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get document: {str(e)}")


@app.delete("/documents/{document_id}")
async def delete_document(document_id: int, username: str = Depends(verify_credentials)):
    """Delete a document and its chunks"""
    if not chroma_client:
        raise HTTPException(status_code=503, detail="ChromaDB unavailable")

    try:
        collection = chroma_client.get_collection(name="documents")

        # Get document to check if exists
        results = collection.get(
            where={"document_id": document_id},
            include=["metadatas"]
        )

        if not results['ids']:
            raise HTTPException(status_code=404, detail="Document not found")

        filename = results['metadatas'][0].get("filename")

        # Delete all chunks
        collection.delete(ids=results['ids'])

        return {
            "success": True,
            "message": f"Document '{filename}' deleted successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}")


@app.get("/documents/search/similar")
async def search_similar(
    query: str,
    top_k: int = 5,
    username: str = Depends(verify_credentials)
):
    """Search for similar document chunks"""
    if not rag_retriever:
        raise HTTPException(status_code=503, detail="RAG service unavailable")

    try:
        results = await rag_retriever.retrieve(
            query=query,
            top_k=top_k,
            similarity_threshold=0.5
        )

        return {
            "query": query,
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@app.get("/")
async def root():
    return {
        "message": "Chatbot API with RAG",
        "docs": "/docs",
        "health": "/health",
        "features": ["chat", "rag", "document_upload"]
    }
