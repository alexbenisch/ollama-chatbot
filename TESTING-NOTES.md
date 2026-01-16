# Testing Notes - ChromaDB Migration

## Migration Status

The PostgreSQL to ChromaDB migration has been successfully completed with all code changes implemented.

### Completed

1. **Docker Infrastructure**
   - Removed PostgreSQL service
   - Added ChromaDB service (chromadb/chroma:latest) on port 8000
   - Fixed healthcheck issue (ChromaDB image doesn't have curl/python binaries)
   - Solution: Removed healthcheck, changed dependency from `service_healthy` to `service_started`

2. **Code Refactoring**
   - Updated `app/rag_utils.py` - RAGRetriever and ingest_document for ChromaDB
   - Updated `app/main.py` - Settings, lifespan manager, all endpoints
   - Updated `app/pyproject.toml` - Removed asyncpg/pgvector, added chromadb
   - Created `manage_chromadb_rag.py` - CLI tool for ChromaDB management

3. **Environment Configuration**
   - Created `docker/.env` with credentials
   - Updated `docker/.env.example`

4. **Documentation**
   - Updated README.md (architecture diagram, env vars, troubleshooting)
   - Updated docs/RAG.md
   - Created docs/CHROMADB-RAG-MANAGEMENT.md

5. **File Cleanup**
   - Deleted docker/init-db.sql (PostgreSQL schema)
   - Deleted manage_postgres_rag.py
   - Deleted docs/postgres-rag-management-guide.md

6. **Ollama Models**
   - Pulled nomic-embed-text (274 MB) - embedding model for RAG
   - Pulled llama3.1:8b (~4.7 GB) - chat model

### Verified Working

- **Health Check**: All services report healthy
  ```json
  {
    "status": "healthy",
    "database": "healthy",
    "ollama": "healthy"
  }
  ```

- **Container Status**: All containers running successfully:
  - ollama (healthy)
  - chromadb (running)
  - fastapi (running)
  - chat-ui (running)
  - caddy (running)

## Testing Checklist

### Document Operations

- [ ] Document upload (.txt files)
- [ ] Document upload (.md files)
- [ ] CSV upload (small file)
- [ ] CSV upload (full FAQ data)
- [ ] Document listing (`GET /documents`)
- [ ] Document retrieval (`GET /documents/{id}`)
- [ ] Document deletion (`DELETE /documents/{id}`)
- [ ] Document search (`GET /documents/search/similar`)

### Chat Operations

- [ ] RAG chat queries (`POST /chat` with `use_rag=true`)
- [ ] Chat without RAG (`POST /chat` with `use_rag=false`)
- [ ] Strict mode enforcement

### Tools

- [ ] manage_chromadb_rag.py CLI tool

### Verified

- [x] Health check (`GET /health`)
- [x] Ollama model pulls (nomic-embed-text)
- [x] ChromaDB connection from FastAPI
- [x] Basic container startup
- [x] Authentication (credentials working)

## Configuration Changes Made

### docker-compose.yml

1. **Removed healthcheck from chromadb service** (curl/python not available in image):
   ```yaml
   chromadb:
     # No healthcheck
   ```

2. **Changed fastapi dependency**:
   ```yaml
   depends_on:
     chromadb:
       condition: service_started
     ollama:
       condition: service_healthy
   ```

## Debugging Commands

```bash
# Check all container status
docker-compose ps

# Check logs
docker logs fastapi
docker logs chromadb
docker logs ollama

# Monitor resources
docker stats

# Test health
curl http://localhost:8000/health

# Test with auth
curl -u "user:password" http://localhost:8000/health

# Check Ollama models
docker exec ollama ollama list

# Check ChromaDB heartbeat (from inside network)
docker exec fastapi python -c "import urllib.request; print(urllib.request.urlopen('http://chromadb:8000/api/v1/heartbeat').read().decode())"

# Use management CLI
python manage_chromadb_rag.py health --chromadb-host http://localhost:8000
python manage_chromadb_rag.py list --chromadb-host http://localhost:8000
```

## Important Notes

- The migration is **code-complete**
- All infrastructure is in place and healthy
- No data migration needed (fresh start with ChromaDB)
- Sample data can be uploaded from `/data/sample/` directory
