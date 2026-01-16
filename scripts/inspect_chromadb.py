#!/usr/bin/env python3
"""Inspect ChromaDB contents"""

import chromadb
import sys

def main():
    # Connect to ChromaDB
    try:
        client = chromadb.HttpClient(host="localhost", port=8000)
        print("✓ Connected to ChromaDB\n")
    except Exception as e:
        print(f"✗ Failed to connect: {e}")
        sys.exit(1)

    # List collections
    try:
        collections = client.list_collections()
        print(f"Collections ({len(collections)}):")
        for coll in collections:
            print(f"  - {coll.name} (metadata: {coll.metadata})")
        print()
    except Exception as e:
        print(f"✗ Failed to list collections: {e}\n")
        return

    # Get documents collection
    try:
        collection = client.get_collection(name="documents")
        print("Collection: 'documents'")
        print(f"  Count: {collection.count()} chunks\n")
    except Exception as e:
        print(f"✗ Collection 'documents' not found: {e}\n")
        return

    # Get all items with metadata
    try:
        results = collection.get(include=["metadatas", "documents"])

        if not results['ids']:
            print("  (empty collection)")
            return

        # Group by filename
        docs_by_filename = {}
        for i, chunk_id in enumerate(results['ids']):
            metadata = results['metadatas'][i]
            document = results['documents'][i]
            filename = metadata.get("filename", "unknown")

            if filename not in docs_by_filename:
                docs_by_filename[filename] = {
                    "chunks": [],
                    "metadata": metadata,
                    "document_id": metadata.get("document_id")
                }

            docs_by_filename[filename]["chunks"].append({
                "chunk_id": chunk_id,
                "text": document,
                "chunk_index": metadata.get("chunk_index", 0)
            })

        print(f"Documents ({len(docs_by_filename)}):\n")
        print("=" * 80)

        for filename, data in sorted(docs_by_filename.items()):
            print(f"\nFilename: {filename}")
            print(f"Document ID: {data['document_id']}")
            print(f"Chunks: {len(data['chunks'])}")
            print(f"Created: {data['metadata'].get('created_at', 'unknown')}")
            print(f"Metadata: char_count={data['metadata'].get('char_count')}, "
                  f"word_count={data['metadata'].get('word_count')}")

            # Show first chunk preview
            if data['chunks']:
                sorted_chunks = sorted(data['chunks'], key=lambda x: x['chunk_index'])
                first_chunk = sorted_chunks[0]['text']
                preview = first_chunk[:200].replace('\n', ' ')
                print(f"Preview: {preview}...")
            print("-" * 80)

    except Exception as e:
        print(f"✗ Failed to retrieve documents: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
