#!/usr/bin/env python3
import chromadb
import sys

# Connect to ChromaDB
client = chromadb.HttpClient(host='chromadb', port=8000)

print("Current collections:")
collections = client.list_collections()
for col in collections:
    print(f"  - {col.name}")

print("\nGetting 'documents' collection...")
try:
    collection = client.get_collection("documents")
    results = collection.get(include=["metadatas"])
    
    print(f"\nCurrent documents ({len(results['ids'])} items):")
    for i, chunk_id in enumerate(results['ids']):
        print(f"  {i+1}. {chunk_id}")
        print(f"     Metadata: {results['metadatas'][i]}")
except Exception as e:
    print(f"Error getting collection: {e}")

print("\n" + "="*50)
print("DELETING 'documents' collection...")
print("="*50)

try:
    client.delete_collection("documents")
    print("✓ Deleted successfully")
except Exception as e:
    print(f"Error deleting: {e}")

print("\nCreating new 'documents' collection...")
collection = client.get_or_create_collection(
    name="documents",
    metadata={"hnsw:space": "cosine"}
)
print("✓ Created successfully")

print("\nFinal collections:")
collections = client.list_collections()
for col in collections:
    print(f"  - {col.name}")
