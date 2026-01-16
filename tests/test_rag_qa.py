"""
Pytest suite for testing RAG system with random Q&A pairs from domain documents.

This test suite:
1. Loads Q&A pairs from SQLite database
2. Randomly selects questions
3. Queries the RAG API
4. Validates responses contain relevant information
"""

import pytest
import sqlite3
import httpx
import random
from typing import List, Dict
from pathlib import Path


# Configuration (can be overridden by environment variables)
import os

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
AUTH_USERNAME = os.getenv("AUTH_USERNAME", "admin")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD", "changeme")
DB_PATH = os.getenv("DB_PATH", "tests/test_data.db")


@pytest.fixture(scope="session")
def db_connection():
    """Create database connection for the test session"""
    # Ensure database exists
    if not Path(DB_PATH).exists():
        pytest.fail(f"Database not found at {DB_PATH}. Run tests/load_test_data.py first.")

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def all_qa_pairs(db_connection) -> List[Dict]:
    """Load all Q&A pairs from database"""
    cursor = db_connection.cursor()
    cursor.execute("""
        SELECT
            qa.id,
            qa.question,
            qa.answer,
            d.filename,
            qa.row_number
        FROM qa_pairs qa
        JOIN documents d ON qa.document_id = d.id
        ORDER BY d.filename, qa.row_number
    """)

    qa_pairs = []
    for row in cursor.fetchall():
        qa_pairs.append({
            "id": row["id"],
            "question": row["question"],
            "answer": row["answer"],
            "filename": row["filename"],
            "row_number": row["row_number"]
        })

    return qa_pairs


@pytest.fixture
def api_client():
    """Create HTTP client with authentication"""
    return httpx.Client(
        base_url=API_BASE_URL,
        auth=(AUTH_USERNAME, AUTH_PASSWORD),
        timeout=120.0
    )


def extract_keywords(text: str, min_length: int = 4) -> set:
    """Extract meaningful keywords from text for validation"""
    import re

    # Common English stop words
    stop_words = {
        'the', 'and', 'or', 'but', 'is', 'are', 'was', 'were', 'will', 'would',
        'have', 'has', 'had', 'can', 'could', 'should', 'may', 'might', 'must',
        'with', 'from', 'into', 'onto', 'upon', 'for', 'about', 'after', 'before',
        'during', 'through', 'over', 'under', 'between', 'among', 'while', 'when',
        'where', 'which', 'what', 'that', 'this', 'these', 'those', 'there', 'here',
        'very', 'also', 'just', 'only', 'then', 'than', 'more', 'most', 'some', 'any',
        'been', 'being', 'does', 'done', 'doing', 'each', 'every', 'either', 'neither',
        'both', 'such', 'other', 'another', 'same', 'much', 'many', 'your', 'their'
    }

    # Tokenize and filter
    words = re.findall(r'\b\w+\b', text.lower())
    keywords = {
        word for word in words
        if len(word) >= min_length and word not in stop_words
    }

    return keywords


class TestRAGSystem:
    """Test RAG system with random Q&A pairs"""

    def test_api_health(self, api_client):
        """Test that API is healthy before running tests"""
        response = api_client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "healthy"
        assert data["ollama"] == "healthy"

    def test_database_loaded(self, all_qa_pairs):
        """Verify database contains Q&A pairs"""
        assert len(all_qa_pairs) > 0, "No Q&A pairs loaded in database"
        print(f"\nLoaded {len(all_qa_pairs)} Q&A pairs from database")

    @pytest.mark.parametrize("iteration", range(10))
    def test_random_questions(self, api_client, all_qa_pairs, iteration):
        """Test RAG system with 10 random questions"""
        # Select random Q&A pair
        qa_pair = random.choice(all_qa_pairs)

        print(f"\n{'='*80}")
        print(f"Test #{iteration + 1}")
        print(f"Question: {qa_pair['question']}")
        print(f"Source: {qa_pair['filename']} (row {qa_pair['row_number']})")
        print(f"{'='*80}")

        # Query RAG API
        response = api_client.post(
            "/chat",
            json={
                "message": qa_pair["question"],
                "use_rag": True,
                "strict_mode": True,
                "top_k": 5
            }
        )

        assert response.status_code == 200, f"API request failed: {response.text}"

        data = response.json()
        rag_response = data["response"]
        sources = data.get("sources", [])

        # Print response
        print(f"\nRAG Response: {rag_response[:200]}...")
        print(f"Sources used: {len(sources)}")
        if sources:
            for i, source in enumerate(sources[:3], 1):
                print(f"  {i}. {source['filename']} (similarity: {source['similarity']:.3f})")

        # Validations
        assert rag_response, "Response should not be empty"
        assert sources, "Should have sources for RAG responses"

        # Check that response is not a refusal
        refusal_phrases = [
            "cannot answer",
            "no relevant information",
            "unable to find",
            "don't have information"
        ]
        is_refusal = any(phrase in rag_response.lower() for phrase in refusal_phrases)
        assert not is_refusal, f"RAG should find relevant documents for known question"

        # Extract keywords from expected answer
        expected_keywords = extract_keywords(qa_pair["answer"], min_length=5)

        # Check if response contains some expected keywords
        response_keywords = extract_keywords(rag_response, min_length=5)
        common_keywords = expected_keywords & response_keywords

        keyword_match_ratio = len(common_keywords) / len(expected_keywords) if expected_keywords else 0

        print(f"\nKeyword Analysis:")
        print(f"  Expected keywords: {len(expected_keywords)}")
        print(f"  Response keywords: {len(response_keywords)}")
        print(f"  Common keywords: {len(common_keywords)}")
        print(f"  Match ratio: {keyword_match_ratio:.2%}")
        if common_keywords:
            print(f"  Sample matches: {list(common_keywords)[:5]}")

        # At least some keyword overlap expected (20% threshold)
        assert keyword_match_ratio > 0.2 or len(common_keywords) >= 3, \
            f"Response should contain relevant keywords from the expected answer"

        # Check similarity scores
        if sources:
            top_similarity = sources[0]["similarity"]
            assert top_similarity > 0.7, \
                f"Top source should have high similarity (got {top_similarity:.3f})"

    def test_unknown_question_strict_mode(self, api_client):
        """Test that unrelated questions are properly rejected in strict mode"""
        response = api_client.post(
            "/chat",
            json={
                "message": "What is the capital of France?",
                "use_rag": True,
                "strict_mode": True,
                "top_k": 3
            }
        )

        assert response.status_code == 200
        data = response.json()

        # In strict mode, should refuse to answer unrelated questions
        refusal_phrases = [
            "cannot answer",
            "no relevant information",
            "not in the provided documents"
        ]

        is_refusal = any(phrase in data["response"].lower() for phrase in refusal_phrases)
        assert is_refusal or not data.get("sources"), \
            "Should refuse or return no sources for unrelated questions in strict mode"

    @pytest.mark.parametrize("sample_size", [5, 10, 20])
    def test_bulk_random_sampling(self, api_client, all_qa_pairs, sample_size):
        """Test multiple random questions in bulk"""
        # Select random sample
        sample = random.sample(all_qa_pairs, min(sample_size, len(all_qa_pairs)))

        success_count = 0
        high_similarity_count = 0

        for qa_pair in sample:
            response = api_client.post(
                "/chat",
                json={
                    "message": qa_pair["question"],
                    "use_rag": True,
                    "strict_mode": True,
                    "top_k": 3
                }
            )

            if response.status_code != 200:
                continue

            data = response.json()

            # Check for refusal
            refusal_phrases = [
                "cannot answer",
                "no relevant information"
            ]
            is_refusal = any(phrase in data["response"].lower() for phrase in refusal_phrases)

            if not is_refusal and data.get("sources"):
                success_count += 1

                # Check similarity
                if data["sources"][0]["similarity"] > 0.85:
                    high_similarity_count += 1

        success_rate = success_count / len(sample)
        high_sim_rate = high_similarity_count / len(sample)

        print(f"\nBulk Test Results (sample_size={sample_size}):")
        print(f"  Success rate: {success_rate:.1%} ({success_count}/{len(sample)})")
        print(f"  High similarity rate: {high_sim_rate:.1%} ({high_similarity_count}/{len(sample)})")

        # At least 80% should get relevant responses
        assert success_rate >= 0.8, \
            f"Expected at least 80% success rate, got {success_rate:.1%}"


class TestDatabaseIntegrity:
    """Test database integrity and structure"""

    def test_database_schema(self, db_connection):
        """Verify database has correct schema"""
        cursor = db_connection.cursor()

        # Check documents table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='documents'")
        assert cursor.fetchone(), "documents table should exist"

        # Check qa_pairs table
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='qa_pairs'")
        assert cursor.fetchone(), "qa_pairs table should exist"

    def test_no_duplicate_questions(self, db_connection):
        """Check for duplicate questions in database"""
        cursor = db_connection.cursor()
        cursor.execute("""
            SELECT question, COUNT(*) as count
            FROM qa_pairs
            GROUP BY question
            HAVING count > 1
        """)

        duplicates = cursor.fetchall()
        if duplicates:
            print("\nWarning: Found duplicate questions:")
            for row in duplicates[:5]:
                print(f"  '{row[0]}' appears {row[1]} times")

    def test_all_questions_nonempty(self, db_connection):
        """Verify all questions are non-empty"""
        cursor = db_connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM qa_pairs WHERE question = '' OR question IS NULL")
        empty_count = cursor.fetchone()[0]
        assert empty_count == 0, f"Found {empty_count} empty questions"

    def test_all_answers_nonempty(self, db_connection):
        """Verify all answers are non-empty"""
        cursor = db_connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM qa_pairs WHERE answer = '' OR answer IS NULL")
        empty_count = cursor.fetchone()[0]
        assert empty_count == 0, f"Found {empty_count} empty answers"


if __name__ == "__main__":
    # Run with: python -m pytest tests/test_rag_qa.py -v
    pytest.main([__file__, "-v", "-s"])
