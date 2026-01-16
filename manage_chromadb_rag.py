#!/usr/bin/env python3
"""ChromaDB RAG Database Management Script"""

import chromadb
import argparse
from datetime import datetime
from typing import Optional


def list_documents(collection):
    """Show all documents"""
    results = collection.get(include=["metadatas"])

    # Group by filename
    docs_by_filename = {}
    for i, chunk_id in enumerate(results['ids']):
        metadata = results['metadatas'][i]
        filename = metadata.get("filename", "unknown")

        if filename not in docs_by_filename:
            docs_by_filename[filename] = {
                "document_id": metadata.get("document_id"),
                "filename": filename,
                "created_at": metadata.get("created_at"),
                "chunk_count": 0,
                "metadata": {
                    k: v for k, v in metadata.items()
                    if k in ["char_count", "word_count", "line_count"]
                }
            }
        docs_by_filename[filename]["chunk_count"] += 1

    print(f"\n=== {len(docs_by_filename)} Documents in ChromaDB ===\n")

    for filename, doc_data in docs_by_filename.items():
        print(f"ID: {doc_data['document_id']}")
        print(f"Filename: {filename}")
        print(f"Created: {doc_data['created_at']}")
        print(f"Chunks: {doc_data['chunk_count']}")
        print(f"Metadata: {doc_data['metadata']}")
        print("-" * 80)


def delete_by_id(collection, doc_id: int):
    """Delete a document by ID"""
    results = collection.get(
        where={"document_id": doc_id},
        include=["metadatas"]
    )

    if not results['ids']:
        print(f"Document with ID {doc_id} not found")
        return

    filename = results['metadatas'][0].get("filename")
    collection.delete(ids=results['ids'])
    print(f"Document '{filename}' (ID: {doc_id}) deleted ({len(results['ids'])} chunks)")


def delete_by_pattern(collection, pattern: str):
    """Delete all documents matching a filename pattern"""
    all_results = collection.get(include=["metadatas"])

    ids_to_delete = [
        chunk_id for i, chunk_id in enumerate(all_results['ids'])
        if pattern in all_results['metadatas'][i].get("filename", "")
    ]

    if ids_to_delete:
        collection.delete(ids=ids_to_delete)
        print(f"{len(ids_to_delete)} chunk(s) with pattern '{pattern}' deleted")
    else:
        print(f"No documents matching pattern '{pattern}'")


def clear_all(collection):
    """Delete all documents"""
    results = collection.get()

    if not results['ids']:
        print("Collection is already empty")
        return

    collection.delete(ids=results['ids'])
    print(f"All {len(results['ids'])} chunks deleted")


def search_documents(collection, query: str):
    """Search for documents based on text content"""
    all_results = collection.get(include=["documents", "metadatas"])

    # Simple text search (case-insensitive)
    matching_docs = {}
    for i, chunk_id in enumerate(all_results['ids']):
        doc_text = all_results['documents'][i].lower()
        if query.lower() in doc_text:
            metadata = all_results['metadatas'][i]
            filename = metadata.get("filename")
            doc_id = metadata.get("document_id")

            key = (doc_id, filename)
            if key not in matching_docs:
                matching_docs[key] = 0
            matching_docs[key] += 1

    print(f"\n=== {len(matching_docs)} documents with '{query}' found ===\n")

    for (doc_id, filename), count in sorted(matching_docs.items(),
                                            key=lambda x: x[1],
                                            reverse=True):
        print(f"ID: {doc_id} | {filename} ({count} matching chunks)")


def health_check(collection):
    """Check the status of the database"""
    results = collection.get(include=["documents", "metadatas"])

    chunk_count = len(results['ids'])

    # Count documents
    unique_files = set()
    for metadata in results['metadatas']:
        unique_files.add(metadata.get("filename"))

    # Average chunk size
    if results['documents']:
        avg_size = sum(len(doc) for doc in results['documents']) / len(results['documents'])
    else:
        avg_size = 0

    # File types
    file_types = {}
    for filename in unique_files:
        ext = filename.split('.')[-1] if '.' in filename else 'unknown'
        file_types[ext] = file_types.get(ext, 0) + 1

    print("\n=== ChromaDB RAG Health Check ===")
    print(f"Documents: {len(unique_files)}")
    print(f"Chunks: {chunk_count}")
    print(f"Average Chunk Size: {avg_size:.0f} characters")

    if file_types:
        print(f"\nFile Types:")
        for ext, count in sorted(file_types.items(), key=lambda x: x[1], reverse=True):
            print(f"  - .{ext}: {count} files")

    print("\nHealth Check successful")


def main():
    parser = argparse.ArgumentParser(description='ChromaDB RAG Management')
    parser.add_argument('action',
                       choices=['list', 'delete-id', 'delete-pattern', 'clear', 'search', 'health'],
                       help='Action to perform')
    parser.add_argument('--id', type=int, help='Document ID to delete')
    parser.add_argument('--pattern', help='Pattern for filename search')
    parser.add_argument('--query', help='Search term for document content')
    parser.add_argument('--chromadb-host',
                       default='http://localhost:8000',
                       help='ChromaDB connection URL')
    parser.add_argument('--collection',
                       default='documents',
                       help='Collection name')

    args = parser.parse_args()

    # Connect to ChromaDB
    try:
        host = args.chromadb_host.replace("http://", "").replace("https://", "").split(":")[0]
        port = int(args.chromadb_host.split(":")[-1])
        client = chromadb.HttpClient(host=host, port=int(port))
        collection = client.get_collection(name=args.collection)
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    try:
        # Execute action
        if args.action == 'list':
            list_documents(collection)

        elif args.action == 'delete-id':
            if not args.id:
                print("Please provide --id")
                return
            delete_by_id(collection, args.id)

        elif args.action == 'delete-pattern':
            if not args.pattern:
                print("Please provide --pattern")
                return
            delete_by_pattern(collection, args.pattern)

        elif args.action == 'clear':
            confirm = input("Really delete ALL documents? (yes/no): ")
            if confirm.lower() == 'yes':
                clear_all(collection)
            else:
                print("Cancelled")

        elif args.action == 'search':
            if not args.query:
                print("Please provide --query")
                return
            search_documents(collection, args.query)

        elif args.action == 'health':
            health_check(collection)

    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    main()
