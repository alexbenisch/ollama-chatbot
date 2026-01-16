# ChromaDB RAG Management Guide

This guide covers managing your ChromaDB vector database for the RAG (Retrieval-Augmented Generation) system.

## Table of Contents
- [Overview](#overview)
- [Management CLI Tool](#management-cli-tool)
- [API Endpoints](#api-endpoints)
- [Backup & Restore](#backup--restore)
- [Performance Tuning](#performance-tuning)
- [Troubleshooting](#troubleshooting)

---

## Overview

The chatbot uses **ChromaDB** as its vector database for storing document embeddings and enabling semantic search. ChromaDB is optimized for vector similarity search and is simpler to manage than traditional databases.

### Architecture

```
Document Upload → Chunking → Embedding (nomic-embed-text) → ChromaDB Storage
Query → Embedding → Vector Similarity Search → Context Retrieval → LLM Response
```

### Key Components

- **Collection**: `documents` - stores all document chunks with embeddings
- **Embedding Model**: `nomic-embed-text` (768 dimensions)
- **Similarity Metric**: Cosine similarity
- **Index Type**: HNSW (Hierarchical Navigable Small World)

---

## Management CLI Tool

The `manage_chromadb_rag.py` script provides command-line access to your ChromaDB database.

### Basic Usage

```bash
./manage_chromadb_rag.py <action> [options]
```

### Available Commands

#### List All Documents

```bash
./manage_chromadb_rag.py list
```

**Output:**
```
=== 15 Documents in ChromaDB ===

ID: 123456789
Filename: user_manual.txt
Created: 2025-12-24T14:30:00
Chunks: 25
Metadata: {'char_count': 12450, 'word_count': 2100, 'line_count': 350}
--------------------------------------------------------------------------------
```

#### Search Documents

Search for documents containing specific text:

```bash
./manage_chromadb_rag.py search --query "installation"
```

**Example:**
```bash
./manage_chromadb_rag.py search --query "Lieferung"
```

#### Delete Document by ID

```bash
./manage_chromadb_rag.py delete-id --id 123456789
```

#### Delete by Filename Pattern

Delete all documents matching a pattern:

```bash
./manage_chromadb_rag.py delete-pattern --pattern "faq_"
```

This would delete all files starting with "faq_" (e.g., `faq_1.txt`, `faq_2.txt`, etc.)

#### Clear All Documents

**⚠️ WARNING: This deletes ALL documents!**

```bash
./manage_chromadb_rag.py clear
```

You'll be prompted for confirmation:
```
Really delete ALL documents? (yes/no): yes
```

#### Health Check

Get database statistics:

```bash
./manage_chromadb_rag.py health
```

**Output:**
```
=== ChromaDB RAG Health Check ===
Documents: 15
Chunks: 342
Average Chunk Size: 485 characters

File Types:
  - .txt: 10 files
  - .csv: 5 files

Health Check successful
```

### Advanced Options

#### Custom ChromaDB Host

```bash
./manage_chromadb_rag.py list --chromadb-host http://localhost:8001
```

#### Custom Collection

```bash
./manage_chromadb_rag.py list --collection my_custom_collection
```

---

## API Endpoints

### Upload Document

**Endpoint:** `POST /documents/upload`

**cURL Example:**
```bash
curl -u "chatbot:password" \
  -F "file=@document.txt" \
  http://localhost:8000/documents/upload
```

**Response:**
```json
{
  "success": true,
  "message": "Document 'document.txt' uploaded successfully",
  "document_id": 123456789,
  "chunks_created": 15
}
```

### Upload CSV (Q&A Pairs)

**Endpoint:** `POST /documents/upload-csv`

**cURL Example:**
```bash
curl -u "chatbot:password" \
  -F "file=@faq.csv" \
  -F "question_column=question" \
  -F "answer_column=answer" \
  http://localhost:8000/documents/upload-csv
```

### List Documents

**Endpoint:** `GET /documents`

**cURL Example:**
```bash
curl -u "chatbot:password" http://localhost:8000/documents
```

**Response:**
```json
[
  {
    "id": 123456789,
    "filename": "user_manual.txt",
    "created_at": "2025-12-24T14:30:00",
    "metadata": {
      "char_count": 12450,
      "word_count": 2100,
      "line_count": 350
    }
  }
]
```

### Get Specific Document

**Endpoint:** `GET /documents/{document_id}`

**cURL Example:**
```bash
curl -u "chatbot:password" http://localhost:8000/documents/123456789
```

### Delete Document

**Endpoint:** `DELETE /documents/{document_id}`

**cURL Example:**
```bash
curl -u "chatbot:password" -X DELETE \
  http://localhost:8000/documents/123456789
```

### Vector Similarity Search

**Endpoint:** `GET /documents/search/similar`

**cURL Example:**
```bash
curl -u "chatbot:password" \
  "http://localhost:8000/documents/search/similar?query=installation&top_k=5"
```

**Response:**
```json
{
  "query": "installation",
  "results": [
    {
      "chunk_id": "user_manual.txt_5",
      "document_id": 123456789,
      "filename": "user_manual.txt",
      "text": "Installation steps: 1. Download the package...",
      "similarity": 0.89
    }
  ]
}
```

---

## Backup & Restore

### Backup ChromaDB Data

ChromaDB stores all data in a Docker volume. To backup:

```bash
# Backup the entire ChromaDB volume
docker run --rm \
  -v docker_chromadb_data:/data \
  -v $(pwd):/backup \
  alpine tar czf /backup/chromadb_backup_$(date +%Y%m%d).tar.gz /data
```

### Restore ChromaDB Data

```bash
# Stop services first
cd docker && docker-compose down

# Restore from backup
docker run --rm \
  -v docker_chromadb_data:/data \
  -v $(pwd):/backup \
  alpine sh -c "cd / && tar xzf /backup/chromadb_backup_20251224.tar.gz"

# Start services
docker-compose up -d
```

### Export Documents via API

For selective backup, export documents through the API:

```bash
# Get all document IDs
curl -u "chatbot:password" http://localhost:8000/documents | jq '.[].id'

# Export specific document
curl -u "chatbot:password" http://localhost:8000/documents/123456789 > document_123456789.json
```

---

## Performance Tuning

### Collection Settings

ChromaDB uses HNSW (Hierarchical Navigable Small World) index for fast similarity search. The collection is configured in `app/rag_utils.py`:

```python
collection = client.create_collection(
    name="documents",
    metadata={
        "hnsw:space": "cosine",          # Similarity metric
        "hnsw:construction_ef": 200,      # Build-time accuracy
        "hnsw:search_ef": 100,            # Query-time accuracy
        "hnsw:M": 16                      # Graph connections
    }
)
```

### Tuning Parameters

| Parameter | Default | Description | Trade-off |
|-----------|---------|-------------|-----------|
| `hnsw:construction_ef` | 200 | Higher = better recall, slower indexing | Quality vs Speed |
| `hnsw:search_ef` | 100 | Higher = better recall, slower search | Accuracy vs Latency |
| `hnsw:M` | 16 | Higher = better recall, more memory | Quality vs Memory |

### Performance Benchmarks

Typical performance with 10,000 document chunks:

- **Vector Search**: ~20-100ms
- **Document Upload**: ~2-5s (depends on document size)
- **Embedding Generation**: ~100-300ms per chunk (via Ollama)

---

## Troubleshooting

### ChromaDB Connection Failed

**Symptom:** API returns "ChromaDB unavailable"

**Solution:**
```bash
# Check if ChromaDB is running
docker logs chromadb

# Check health endpoint
curl http://localhost:8001/api/v1/heartbeat

# Restart ChromaDB
docker-compose restart chromadb
```

### Slow Vector Search

**Symptom:** Queries taking >1 second

**Possible Causes:**
1. Too many documents (>100k chunks)
2. Low `hnsw:search_ef` setting
3. ChromaDB not enough memory

**Solutions:**
```bash
# Check collection size
./manage_chromadb_rag.py health

# Increase Docker memory allocation
# Edit docker-compose.yml:
services:
  chromadb:
    mem_limit: 2g  # Increase from default
```

### Documents Not Found After Upload

**Symptom:** Uploaded documents don't appear in search

**Solution:**
```bash
# Verify document was created
./manage_chromadb_rag.py list

# Check API logs
docker logs fastapi

# Try re-uploading
curl -u "chatbot:password" -F "file=@test.txt" http://localhost:8000/documents/upload
```

### Embedding Generation Fails

**Symptom:** Upload fails with "Failed to ingest document"

**Solution:**
```bash
# Check if Ollama is running
docker logs ollama

# Verify embedding model is loaded
docker exec ollama ollama list

# Pull embedding model if missing
docker exec ollama ollama pull nomic-embed-text
```

### Collection Doesn't Exist

**Symptom:** "Collection 'documents' not found"

**Solution:**
```bash
# Collection is auto-created on first document upload
# Or create it manually via API:
curl -u "chatbot:password" -F "file=@test.txt" http://localhost:8000/documents/upload
```

---

## Best Practices

### Document Management

1. **Chunk Size**: Default 500 characters works well for most documents
2. **Overlap**: 50 character overlap ensures continuity
3. **File Naming**: Use descriptive filenames (they're searchable)
4. **Metadata**: Automatically extracted (character/word/line counts)

### Search Optimization

1. **Similarity Threshold**: Default 0.7 (70% match) is balanced
   - Lower (0.5-0.6): More results, less relevant
   - Higher (0.8-0.9): Fewer results, highly relevant

2. **Top-K Results**: Default 5 chunks per query
   - Increase for broader context
   - Decrease for focused responses

### Maintenance

1. **Regular Backups**: Weekly ChromaDB volume backups
2. **Monitor Size**: Check health regularly
3. **Clean Old Docs**: Remove outdated documents
4. **Update Dependencies**: Keep ChromaDB image updated

---

## Migration from PostgreSQL

If migrating from the old PostgreSQL/pgvector setup:

1. **No automatic migration** - ChromaDB and PostgreSQL use different storage
2. **Re-upload documents** through the API
3. **Conversation history removed** - fresh start with ChromaDB
4. **Same embedding model** - nomic-embed-text (768 dims) maintained

### Re-Upload Process

```bash
# Export from old PostgreSQL (if still running)
docker exec postgres pg_dump -U chatbot chatbot_db > old_backup.sql

# Extract document content from SQL dump (manual)
# Re-upload via new API endpoints

# Or upload fresh documents from source files
for file in data/sample/*.csv; do
  curl -u "chatbot:password" \
    -F "file=@$file" \
    -F "question_column=question" \
    -F "answer_column=answer" \
    http://localhost:8000/documents/upload-csv
done
```

---

## Additional Resources

- **ChromaDB Documentation**: https://docs.trychroma.com
- **Ollama Embeddings**: https://ollama.com/library/nomic-embed-text
- **FastAPI Docs**: http://localhost:8000/docs (when running)
- **Repository**: https://github.com/alexbenisch/local-ollama-chatbot
