# RAG System Test Suite

Comprehensive pytest test suite for validating the RAG (Retrieval-Augmented Generation) chatbot system with Q&A data.

## Overview

This test suite:
- Loads Q&A pairs from CSV files into a SQLite database
- Randomly selects questions from the database
- Queries the RAG API with these questions
- Validates that responses contain relevant information
- Checks similarity scores and keyword matching

## Files

- `load_test_data.py` - Script to load CSV files into SQLite database
- `test_rag_qa.py` - Main pytest test suite
- `test_data.db` - SQLite database with Q&A pairs (generated)
- `conftest.py` - Pytest configuration
- `pytest.ini` - Pytest settings
- `requirements.txt` - Python dependencies

## Setup

### 1. Install Dependencies

```bash
pip install -r tests/requirements.txt
```

### 2. Load Test Data

Load all CSV files from `data/sample/` into SQLite database:

```bash
python tests/load_test_data.py
```

This will:
- Create `tests/test_data.db`
- Load all Q&A pairs from CSV files
- Display statistics about loaded data

### 3. Verify Database

Check the database was created successfully:

```bash
sqlite3 tests/test_data.db "SELECT COUNT(*) as total_questions FROM qa_pairs"
```

## Running Tests

### Run All Tests

```bash
pytest tests/test_rag_qa.py -v
```

### Run Specific Test Classes

```bash
# Test RAG system only
pytest tests/test_rag_qa.py::TestRAGSystem -v

# Test database integrity only
pytest tests/test_rag_qa.py::TestDatabaseIntegrity -v
```

### Run Specific Tests

```bash
# Test API health
pytest tests/test_rag_qa.py::TestRAGSystem::test_api_health -v

# Test random questions (10 iterations)
pytest tests/test_rag_qa.py::TestRAGSystem::test_random_questions -v
```

### Run with Different Output Levels

```bash
# Verbose with stdout
pytest tests/test_rag_qa.py -v -s

# Show only failures
pytest tests/test_rag_qa.py -q

# Stop on first failure
pytest tests/test_rag_qa.py -x
```

## Test Categories

### 1. API Health Tests

- `test_api_health` - Verify API is responding and healthy

### 2. Database Tests

- `test_database_loaded` - Verify database contains Q&A pairs
- `test_database_schema` - Check database structure
- `test_no_duplicate_questions` - Find duplicate questions
- `test_all_questions_nonempty` - Verify data quality
- `test_all_answers_nonempty` - Verify data quality

### 3. Random Q&A Tests

- `test_random_questions` - Test 10 random questions (parametrized)
- `test_bulk_random_sampling` - Test 5, 10, and 20 random samples
- Tests validate:
  - API responds successfully
  - Sources are returned
  - Response is not a refusal
  - Keyword overlap with expected answer
  - Similarity scores are above threshold

### 4. Specific Question Tests

- `test_unknown_question_strict_mode` - Verify unrelated questions are rejected

## Test Validation Criteria

Each random Q&A test validates:

1. **API Response**: Status code 200, non-empty response
2. **Sources**: At least one source document returned
3. **No Refusal**: Response doesn't contain refusal phrases
4. **Keyword Matching**: At least 20% keyword overlap OR 3+ common keywords
5. **Similarity Score**: Top source has similarity > 0.7 (70%)

## Database Schema

### `documents` Table

| Column    | Type      | Description                |
|-----------|-----------|----------------------------|
| id        | INTEGER   | Primary key                |
| filename  | TEXT      | CSV filename               |
| loaded_at | TIMESTAMP | When file was loaded       |

### `qa_pairs` Table

| Column       | Type      | Description                |
|--------------|-----------|----------------------------|
| id           | INTEGER   | Primary key                |
| document_id  | INTEGER   | Foreign key to documents   |
| row_number   | INTEGER   | Row number in source CSV   |
| question     | TEXT      | Question text              |
| answer       | TEXT      | Answer text                |
| created_at   | TIMESTAMP | When record was created    |

## Troubleshooting

### Database Not Found

If you get "Database not found" error:

```bash
python tests/load_test_data.py
```

### API Connection Error

Check that the API is accessible:

```bash
curl -u "user:password" http://localhost:8000/health
```

### Low Success Rate

If tests show low success rate (<80%):
1. Check RAG system is properly configured
2. Verify documents were uploaded correctly
3. Check similarity thresholds in `app/main.py`

## Configuration

Edit configuration via environment variables in `test_rag_qa.py`:

```python
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
AUTH_USERNAME = os.getenv("AUTH_USERNAME", "admin")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD", "changeme")
DB_PATH = os.getenv("DB_PATH", "tests/test_data.db")
```

## Continuous Integration

To run tests in CI/CD:

```bash
# Install dependencies
pip install -r tests/requirements.txt

# Load test data
python tests/load_test_data.py

# Run tests with JUnit XML output
pytest tests/test_rag_qa.py --junitxml=test-results.xml -v
```

## License

Part of the ollama-chatbot project.
