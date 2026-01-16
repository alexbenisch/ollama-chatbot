#!/usr/bin/env python3
import chromadb
import argparse

def list_documents(collection):
    """Zeigt alle Dokumente an"""
    results = collection.get()
    print(f"\n=== {len(results['ids'])} Dokumente in der Collection ===\n")
    
    for i, doc_id in enumerate(results['ids']):
        metadata = results['metadatas'][i] if results['metadatas'] else {}
        preview = results['documents'][i][:150] if results['documents'] else ""
        print(f"ID: {doc_id}")
        print(f"Metadata: {metadata}")
        print(f"Preview: {preview}...")
        print("-" * 80)

def delete_by_ids(collection, ids):
    """Löscht Dokumente nach IDs"""
    collection.delete(ids=ids)
    print(f"✓ {len(ids)} Dokument(e) gelöscht")

def delete_by_source(collection, source):
    """Löscht alle Dokumente einer Source"""
    collection.delete(where={"source": source})
    print(f"✓ Alle Dokumente mit source='{source}' gelöscht")

def clear_collection(collection):
    """Löscht alle Dokumente"""
    results = collection.get()
    if results['ids']:
        collection.delete(ids=results['ids'])
        print(f"✓ Alle {len(results['ids'])} Dokumente gelöscht")
    else:
        print("Collection ist bereits leer")

def main():
    parser = argparse.ArgumentParser(description='ChromaDB Verwaltung')
    parser.add_argument('action', choices=['list', 'delete-ids', 'delete-source', 'clear'],
                       help='Aktion die ausgeführt werden soll')
    parser.add_argument('--ids', nargs='+', help='IDs zum Löschen')
    parser.add_argument('--source', help='Source zum Löschen')
    parser.add_argument('--db-path', default='./chroma_db', help='Pfad zur ChromaDB')
    parser.add_argument('--collection', default='documents', help='Collection Name')
    
    args = parser.parse_args()
    
    # ChromaDB verbinden
    client = chromadb.PersistentClient(path=args.db_path)
    
    try:
        collection = client.get_collection(name=args.collection)
    except Exception as e:
        print(f"❌ Collection '{args.collection}' nicht gefunden: {e}")
        return
    
    # Aktion ausführen
    if args.action == 'list':
        list_documents(collection)
    
    elif args.action == 'delete-ids':
        if not args.ids:
            print("❌ Bitte IDs mit --ids angeben")
            return
        delete_by_ids(collection, args.ids)
    
    elif args.action == 'delete-source':
        if not args.source:
            print("❌ Bitte Source mit --source angeben")
            return
        delete_by_source(collection, args.source)
    
    elif args.action == 'clear':
        confirm = input("⚠️  Wirklich ALLE Dokumente löschen? (ja/nein): ")
        if confirm.lower() == 'ja':
            clear_collection(collection)
        else:
            print("Abgebrochen")

if __name__ == "__main__":
    main()
