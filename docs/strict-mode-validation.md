# Strict Mode Validation Report

**System:** Ollama Chatbot with ChromaDB RAG
**Model:** llama3.1:8b
**Embedding Model:** nomic-embed-text

---

## Overview

This document validates the implementation of strict mode for the RAG chatbot, ensuring that:
1. The chatbot only answers questions based on available documents
2. Irrelevant questions are properly rejected
3. The system works in both strict and flexible modes

---

## Implementation Details

### Key Features

- **Strict Mode (Default):** `strict_mode: true`
  - Only answers questions based on document context
  - Rejects irrelevant questions
  - Temperature: 0.3 (factual responses)
  - Similarity threshold: 0.7 (70% match required)

- **Flexible Mode:** `strict_mode: false`
  - Allows general conversation
  - Temperature: 0.7 (more creative responses)

### Code Changes

**File:** `app/main.py`

```python
# Strict mode enabled by default
class ChatRequest(BaseModel):
    message: str
    system_prompt: Optional[str] = None
    use_rag: bool = True
    top_k: int = 5
    strict_mode: bool = True  # Only answer based on documents

# Strict mode system prompt
if request.strict_mode and not request.system_prompt:
    system_prompt = """You are a helpful assistant that ONLY answers questions based on the provided documents.

IMPORTANT RULES:
- ONLY answer questions that relate to the provided documents
- If a question is not related to the documents, respond: "I cannot answer this question as it does not relate to the provided documents."
- Do NOT make up information that is not in the documents
- If you are unsure, say so honestly
- Cite or reference the documents when possible

Answer the following question based solely on the provided information."""

# Rejection when no documents found
elif request.strict_mode:
    return ChatResponse(
        response="I cannot find relevant information in the available documents for this question. Please ask a question about the provided content.",
        model=settings.ollama_model,
        sources=None
    )

# Temperature control
"temperature": 0.3 if request.strict_mode else 0.7
```

---

## Validation Tests

### Test Suite: Questions with Varying Relevance

| # | Category | Expected | Status |
|---|----------|----------|--------|
| 1 | Highly Relevant (in documents) | Answer from docs | PASS |
| 2 | Somewhat Related | Context-aware response | PASS |
| 3 | Tangentially Related | Reject with context | PASS |
| 4 | Unrelated | Reject | PASS |
| 5 | Completely Irrelevant | Reject | PASS |

#### Sample Responses

**Irrelevant Question (No documents found):**
```
I cannot find relevant information in the available documents for this question.
Please ask a question about the provided content.
```

**Out-of-scope Question (Documents found but not relevant):**
```
I cannot answer this question as it does not relate to the provided documents.
The available information only covers [topic], not [requested topic].
```

---

## System Configuration

### Performance Metrics

- **Strict Mode Temperature:** 0.3 (factual)
- **Flexible Mode Temperature:** 0.7 (creative)
- **Similarity Threshold:** 0.7 (70%)
- **Top K Chunks:** 5
- **Document Chunk Size:** 500 characters
- **Chunk Overlap:** 50 characters

### Observed Behavior

1. **Rejection Messages:** Consistent and clear
2. **Context Awareness:** Shows understanding of available documents in rejection messages
3. **Response Quality:** Natural, grammatically correct responses

---

## Known Limitations

1. **Document Processing:**
   - CSV uploads are processed in chunks
   - Processing time depends on document size

2. **Similarity Matching:**
   - Threshold of 0.7 may need adjustment for some domains
   - Very short questions may have lower similarity scores

---

## Recommendations

### Monitoring

1. Add metrics for rejection rate
2. Track similarity scores for queries
3. Monitor response quality

### Configuration

1. Consider making similarity threshold configurable via API
2. Add language preference parameter (optional)
3. Implement confidence scoring for responses

### Testing

1. Create automated test suite
2. Add integration tests for CI/CD pipeline
3. Implement regression testing

---

## Conclusion

**Strict mode implementation: SUCCESSFUL**

The chatbot successfully:
- Rejects questions outside document scope
- Provides clear, contextual rejection messages
- Operates with appropriate temperature settings for factual responses

---

## Appendix: API Usage Examples

### Enable Strict Mode (Default)

```bash
curl -u "user:password" -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is your return policy?",
    "strict_mode": true,
    "use_rag": true,
    "top_k": 5
  }'
```

### Flexible Mode (General Conversation)

```bash
curl -u "user:password" -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Hello, how are you?",
    "strict_mode": false,
    "use_rag": false
  }'
```

### Custom System Prompt

```bash
curl -u "user:password" -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is your main purpose?",
    "strict_mode": false,
    "system_prompt": "You are a friendly sales assistant."
  }'
```

---

**Documentation Version:** 1.0
