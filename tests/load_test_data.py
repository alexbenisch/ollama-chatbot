#!/usr/bin/env python3
"""Load Q&A data from CSV files into SQLite database for testing"""

import sqlite3
import csv
from pathlib import Path


def create_database(db_path: str = "tests/test_data.db"):
    """Create SQLite database with schema for Q&A data"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create tables
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS qa_pairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            row_number INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (document_id) REFERENCES documents(id)
        )
    """)

    # Create indexes for faster queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_document_id ON qa_pairs(document_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_question ON qa_pairs(question)")

    conn.commit()
    return conn


def load_csv_files(conn: sqlite3.Connection, data_dir: str = "data/sample"):
    """Load all CSV files from directory into database"""
    cursor = conn.cursor()
    data_path = Path(data_dir)

    # Clear existing data
    cursor.execute("DELETE FROM qa_pairs")
    cursor.execute("DELETE FROM documents")
    conn.commit()

    total_loaded = 0

    # Process each CSV file
    for csv_file in sorted(data_path.glob("*.csv")):
        print(f"Loading {csv_file.name}...")

        # Insert document record
        cursor.execute(
            "INSERT INTO documents (filename) VALUES (?)",
            (csv_file.name,)
        )
        document_id = cursor.lastrowid

        # Read and insert Q&A pairs
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            row_count = 0

            for i, row in enumerate(reader, start=1):
                if 'question' not in row or 'answer' not in row:
                    continue

                question = row['question'].strip()
                answer = row['answer'].strip()

                if not question or not answer:
                    continue

                cursor.execute(
                    """
                    INSERT INTO qa_pairs (document_id, row_number, question, answer)
                    VALUES (?, ?, ?, ?)
                    """,
                    (document_id, i, question, answer)
                )
                row_count += 1

            print(f"  Loaded {row_count} Q&A pairs from {csv_file.name}")
            total_loaded += row_count

    conn.commit()
    print(f"\nTotal: {total_loaded} Q&A pairs loaded from {len(list(data_path.glob('*.csv')))} files")

    return total_loaded


def get_statistics(conn: sqlite3.Connection):
    """Print database statistics"""
    cursor = conn.cursor()

    # Count documents
    cursor.execute("SELECT COUNT(*) FROM documents")
    doc_count = cursor.fetchone()[0]

    # Count Q&A pairs
    cursor.execute("SELECT COUNT(*) FROM qa_pairs")
    qa_count = cursor.fetchone()[0]

    # Get per-document stats
    cursor.execute("""
        SELECT d.filename, COUNT(qa.id) as qa_count
        FROM documents d
        LEFT JOIN qa_pairs qa ON d.id = qa.document_id
        GROUP BY d.id
        ORDER BY d.filename
    """)

    print("\nDatabase Statistics:")
    print("=" * 60)
    print(f"Total Documents: {doc_count}")
    print(f"Total Q&A Pairs: {qa_count}")
    print("\nPer-Document Breakdown:")
    for filename, count in cursor.fetchall():
        print(f"  {filename}: {count} pairs")


if __name__ == "__main__":
    import sys

    db_path = sys.argv[1] if len(sys.argv) > 1 else "tests/test_data.db"
    data_dir = sys.argv[2] if len(sys.argv) > 2 else "data/sample"

    print(f"Creating database at {db_path}...")
    conn = create_database(db_path)

    print(f"\nLoading CSV files from {data_dir}...")
    load_csv_files(conn, data_dir)

    get_statistics(conn)

    conn.close()
    print(f"\nDatabase created successfully: {db_path}")
