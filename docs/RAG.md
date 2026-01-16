# RAG (Retrieval-Augmented Generation) Guide

This chatbot includes built-in RAG capabilities to answer questions based on your custom documents and knowledge base.

## What is RAG?

RAG (Retrieval-Augmented Generation) enhances the chatbot's responses by:
1. **Retrieving** relevant information from your document database
2. **Augmenting** the prompt with this context
3. **Generating** accurate, grounded answers based on your data

This ensures the chatbot answers based on **your** documents, not just its training data.

## Architecture

```
┌──────────────┐
│ User Question│
└──────┬───────┘
       │
       ▼
┌──────────────────┐
│ Generate Embedding│  (nomic-embed-text)
└──────┬───────────┘
       │
       ▼
┌──────────────────────┐
│ Vector Similarity    │
│ Search (pgvector)    │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ Retrieve Top-K       │
│ Relevant Chunks      │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ Format Context +     │
│ Original Question    │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ LLM Generates Answer │
│ (llama3.1:8b)        │
└──────┬───────────────┘
       │
       ▼
┌──────────────────────┐
│ Response with Sources│
└──────────────────────┘
```

## Components

### 1. Vector Database (pgvector)
- PostgreSQL extension for vector similarity search
- Stores 768-dimensional embeddings
- Uses cosine similarity for retrieval

### 2. Embedding Model (nomic-embed-text)
- Converts text to vector embeddings
- 768-dimensional vectors
- Runs locally via Ollama

### 3. Document Processing
- Automatic text chunking (500 characters, 50 overlap)
- Metadata extraction
- Smart chunk boundaries (paragraphs, sentences)

### 4. Retrieval System
- Similarity threshold: 0.7 (configurable)
- Top-K results: 5 (configurable)
- Returns sources with similarity scores

## How to Use RAG

### 1. Upload Documents

#### Via API

**Upload a single text/markdown file:**
```bash
curl -u "username:password" \
  -F "file=@document.txt" \
  http://localhost:8000/documents/upload
```

**Upload a CSV with Q&A pairs:**
```bash
curl -u "username:password" \
  -F "file=@FAQ.csv" \
  -F "question_column=question" \
  -F "answer_column=answer" \
  http://localhost:8000/documents/upload-csv
```

#### Via GitOps (Automatic)

Simply add your documents to the repository:
- Place `.txt` or `.md` files in the `data/` directory
- Or place them in the root directory
- They'll be automatically imported during deployment

Example structure:
```
local-ollama-chatbot/
├── data/
│   ├── product_info.txt
│   ├── company_policies.md
│   └── FAQ.csv
├── bonsai_e-commerce_shop_FAQ.txt
└── ...
```

When you push to `main`, GitHub Actions will automatically:
1. Deploy the updated code
2. Import all documents into the RAG database
3. Make them available for chatbot queries

### 2. Chat with RAG

**Python example:**
```python
import requests

response = requests.post(
    "http://localhost:8000/chat",
    auth=("username", "password"),
    json={
        "message": "How often should I water my bonsai?",
        "use_rag": True,  # Enable RAG (default: true)
        "top_k": 5        # Number of relevant chunks to retrieve
    }
)

result = response.json()
print(result["response"])

# View sources used
if result.get("sources"):
    for source in result["sources"]:
        print(f"Source: {source['filename']} (similarity: {source['similarity']})")
```

**cURL example:**
```bash
curl -u "username:password" \
  -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is the shipping policy?",
    "use_rag": true
  }'
```

### 3. Manage Documents

**List all documents:**
```bash
curl -u "username:password" \
  http://localhost:8000/documents
```

**Get document details:**
```bash
curl -u "username:password" \
  http://localhost:8000/documents/1
```

**Delete a document:**
```bash
curl -u "username:password" \
  -X DELETE \
  http://localhost:8000/documents/1
```

**Search for similar chunks:**
```bash
curl -u "username:password" \
  "http://localhost:8000/documents/search/similar?query=shipping&top_k=3"
```

## Document Formats

### Text Files (.txt, .md)

Any plain text or markdown file:
```text
# Product Information

Our bonsai trees are carefully selected...

## Care Instructions

Water your bonsai when the top layer...
```

### CSV Files (.csv)

CSV with question/answer columns:
```csv
question,answer
"How do I water my bonsai?","Water when the top soil feels dry..."
"What light do bonsai need?","Most bonsai prefer bright, indirect light..."
```

The column names can be customized when uploading.

## Configuration

### Chunk Size

Default: 500 characters with 50 character overlap

Modify in `app/rag_utils.py`:
```python
chunks = processor.chunk_text(content, chunk_size=500, overlap=50)
```

### Similarity Threshold

Default: 0.7 (70% similarity)

Modify when retrieving:
```python
results = await rag_retriever.retrieve(
    query=query,
    similarity_threshold=0.7  # Adjust this value
)
```

### Top-K Results

Default: 5 chunks

Adjust in chat request:
```json
{
  "message": "Your question",
  "top_k": 10
}
```

## Best Practices

### 1. Document Preparation

- **Keep documents focused**: One topic per document
- **Use clear headings**: Helps with chunking
- **Break up long paragraphs**: Improves retrieval accuracy
- **Include keywords**: Match how users will ask questions

### 2. Chunk Optimization

- **Default settings work well** for most use cases
- **Smaller chunks** (300-400 chars): Better for specific facts
- **Larger chunks** (700-1000 chars): Better for conceptual information

### 3. Query Optimization

- **Be specific**: "How to water ficus bonsai?" vs "bonsai care"
- **Use domain terminology**: Match language in your documents
- **Ask one thing at a time**: Focused questions get better retrieval

### 4. Monitoring

Check which sources were used:
```python
if response.get("sources"):
    print("Used sources:")
    for s in response["sources"]:
        print(f"  - {s['filename']} (score: {s['similarity']:.2f})")
```

## Troubleshooting

### No relevant documents found

**Symptoms:** Response doesn't use your documents

**Solutions:**
1. Check documents are uploaded: `GET /documents`
2. Lower similarity threshold: `similarity_threshold=0.5`
3. Test search directly: `GET /documents/search/similar?query=test`
4. Ensure embedding model is running: `docker exec ollama ollama list`

### Slow embedding generation

**Symptoms:** Document upload or search is slow

**Solutions:**
1. Check Ollama resources: Embeddings need memory
2. Reduce document size: Split large files
3. Upload during low-traffic times

### Irrelevant chunks retrieved

**Symptoms:** Retrieved chunks don't match the query

**Solutions:**
1. Increase similarity threshold: `similarity_threshold=0.8`
2. Reduce top_k: `top_k=3`
3. Improve document quality: Add clearer headings and structure

### Database errors

**Symptoms:** Vector errors or dimension mismatches

**Solutions:**
```bash
# Rebuild database
cd docker
docker-compose down
docker volume rm docker_postgres_data
docker-compose up -d
```

## API Reference

### POST /documents/upload

Upload a text or markdown file.

**Request:**
```
Content-Type: multipart/form-data
file: (binary)
```

**Response:**
```json
{
  "success": true,
  "message": "Document 'file.txt' uploaded successfully",
  "document_id": 1,
  "chunks_created": 15
}
```

### POST /documents/upload-csv

Upload a CSV with Q&A pairs.

**Request:**
```
Content-Type: multipart/form-data
file: (binary)
question_column: "question" (default)
answer_column: "answer" (default)
```

**Response:**
```json
{
  "success": true,
  "message": "Imported 20 Q&A pairs from CSV",
  "documents_created": 20
}
```

### GET /documents

List all documents.

**Response:**
```json
[
  {
    "id": 1,
    "filename": "faq.txt",
    "created_at": "2025-11-20T12:00:00",
    "metadata": {
      "char_count": 5000,
      "word_count": 800
    }
  }
]
```

### GET /documents/{id}

Get document details including full content.

### DELETE /documents/{id}

Delete a document and all its chunks.

### GET /documents/search/similar

Search for similar document chunks.

**Parameters:**
- `query`: Search query (required)
- `top_k`: Number of results (default: 5)

## Performance Tips

1. **Batch uploads**: Upload multiple documents before restarting
2. **Monitor chunk count**: Very large documents may slow queries
3. **Use appropriate top_k**: Start with 5, adjust based on results
4. **Index optimization**: Database indexes are pre-configured for performance

## Advanced Usage

### Custom System Prompts with RAG

```json
{
  "message": "What's the return policy?",
  "system_prompt": "You are a helpful customer service agent. Answer based ONLY on the provided information. If unsure, say so.",
  "use_rag": true
}
```

### Disable RAG for specific queries

```json
{
  "message": "Write a poem about bonsai",
  "use_rag": false
}
```

### Test retrieval without generating response

```bash
curl -u "user:pass" \
  "http://localhost:8000/documents/search/similar?query=shipping policy&top_k=3"
```

## Next Steps

- [Security Best Practices](SECURITY.md)
- [GitOps Deployment](GITOPS.md)
- [API Documentation](http://localhost:8000/docs)
