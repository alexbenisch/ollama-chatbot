# ChromaDB Management und Chatbot Einschränkung

## Inhaltsverzeichnis
1. [Chatbot auf Dokumente beschränken](#chatbot-auf-dokumente-beschränken)
2. [ChromaDB Dokumente löschen](#chromadb-dokumente-löschen)
3. [Management Scripts](#management-scripts)
4. [Best Practices](#best-practices)

---

## Chatbot auf Dokumente beschränken

### 1. System Prompt Anpassung

Erweitere deinen System Prompt, um den Kontext strikt zu begrenzen:

```python
system_prompt = """Du bist ein hilfreicher Assistent, der NUR Fragen basierend auf den bereitgestellten Dokumenten beantwortet.

WICHTIGE REGELN:
- Beantworte NUR Fragen, die sich auf die bereitgestellten Dokumente beziehen
- Wenn eine Frage nicht mit den Dokumenten zusammenhängt, antworte: "Diese Frage kann ich nicht beantworten, da sie sich nicht auf die bereitgestellten Dokumente bezieht."
- Erfinde KEINE Informationen, die nicht in den Dokumenten stehen
- Wenn du dir nicht sicher bist, sage das ehrlich

Kontext aus den Dokumenten:
{context}

Beantworte die folgende Frage basierend ausschließlich auf diesem Kontext."""
```

### 2. Relevanz-Check vor der Antwort

Implementiere einen zweistufigen Ansatz:

```python
def check_question_relevance(question: str, context: str, llm_client) -> bool:
    """Prüft ob die Frage zum Kontext passt"""
    relevance_prompt = f"""Analysiere ob die folgende Frage sich auf den gegebenen Kontext bezieht.

Kontext: {context[:500]}...

Frage: {question}

Antworte nur mit 'JA' wenn die Frage sich auf den Kontext bezieht, sonst 'NEIN'."""

    response = llm_client.chat.completions.create(
        model="llama3.2",
        messages=[{"role": "user", "content": relevance_prompt}],
        temperature=0.1
    )
    
    return "JA" in response.choices[0].message.content.upper()

# In deiner Chat-Funktion:
if not check_question_relevance(question, retrieved_context, ollama_client):
    return {
        "answer": "Diese Frage bezieht sich nicht auf die bereitgestellten Dokumente. Bitte stelle eine Frage zu den verfügbaren Inhalten.",
        "sources": []
    }
```

### 3. Similarity Threshold erhöhen

In deinem RAG-Retrieval solltest du einen höheren Similarity-Threshold setzen:

```python
def retrieve_context(query: str, collection, top_k: int = 3, threshold: float = 0.7):
    """Retrieve mit Mindest-Ähnlichkeit"""
    results = collection.query(
        query_texts=[query],
        n_results=top_k
    )
    
    # Filter nach Similarity Score
    if results['distances'][0]:
        filtered_docs = [
            doc for doc, dist in zip(results['documents'][0], results['distances'][0])
            if (1 - dist) >= threshold  # ChromaDB nutzt Distance, nicht Similarity
        ]
        
        if not filtered_docs:
            return None  # Keine relevanten Dokumente gefunden
            
        return "\n\n".join(filtered_docs)
    
    return None
```

### 4. Guardrails mit zweitem LLM Call

Prüfe die generierte Antwort nochmal:

```python
def validate_answer(question: str, answer: str, context: str, llm_client) -> bool:
    """Validiert ob die Antwort wirklich auf dem Kontext basiert"""
    validation_prompt = f"""Prüfe ob die folgende Antwort ausschließlich auf dem gegebenen Kontext basiert.

Kontext: {context}

Frage: {question}
Antwort: {answer}

Enthält die Antwort Informationen die NICHT im Kontext stehen? Antworte nur mit JA oder NEIN."""

    response = llm_client.chat.completions.create(
        model="llama3.2",
        messages=[{"role": "user", "content": validation_prompt}],
        temperature=0.1
    )
    
    return "NEIN" in response.choices[0].message.content.upper()
```

### 5. Integration in FastAPI App

```python
@app.post("/chat")
async def chat(request: ChatRequest):
    # 1. Retrieve Context
    context = retrieve_context(request.question, collection, threshold=0.7)
    
    if context is None:
        return {
            "answer": "Zu dieser Frage finde ich keine relevanten Informationen in den Dokumenten.",
            "sources": []
        }
    
    # 2. Relevanz Check
    if not check_question_relevance(request.question, context, ollama_client):
        return {
            "answer": "Diese Frage bezieht sich nicht auf die verfügbaren Dokumente.",
            "sources": []
        }
    
    # 3. Generate Answer
    enhanced_prompt = system_prompt.format(context=context)
    response = ollama_client.chat.completions.create(
        model="llama3.2",
        messages=[
            {"role": "system", "content": enhanced_prompt},
            {"role": "user", "content": request.question}
        ],
        temperature=0.3  # Niedrige Temperature für faktische Antworten
    )
    
    answer = response.choices[0].message.content
    
    # 4. Answer Validation
    if not validate_answer(request.question, answer, context, ollama_client):
        return {
            "answer": "Ich kann diese Frage nicht zuverlässig aus den Dokumenten beantworten.",
            "sources": []
        }
    
    return {"answer": answer, "sources": extract_sources(context)}
```

### 6. Zusätzliche Maßnahmen

**Temperature senken**: Setze `temperature=0.2` oder niedriger für konsistentere, weniger kreative Antworten.

**Few-Shot Examples**: Füge Beispiele in den System Prompt ein:

```python
examples = """
Beispiele:

Frage: "Was ist die Hauptstadt von Deutschland?"
Antwort: "Diese Frage bezieht sich nicht auf die bereitgestellten Dokumente."

Frage: "Wie installiere ich das Produkt?" (wenn im Dokument erklärt)
Antwort: "Laut Dokumentation erfolgt die Installation durch..."
"""
```

---

## ChromaDB Dokumente löschen

### 1. Alle Dokumente einer Collection löschen

Die einfachste Methode ist, die gesamte Collection zu löschen und neu zu erstellen:

```python
import chromadb

client = chromadb.PersistentClient(path="./chroma_db")

# Collection löschen
client.delete_collection(name="documents")

# Neu erstellen
collection = client.create_collection(
    name="documents",
    metadata={"hnsw:space": "cosine"}
)
```

### 2. Spezifische Dokumente nach IDs löschen

Wenn du die IDs der zu löschenden Dokumente kennst:

```python
collection = client.get_collection(name="documents")

# Einzelne ID löschen
collection.delete(ids=["doc_1"])

# Mehrere IDs löschen
collection.delete(ids=["doc_1", "doc_2", "doc_3"])
```

### 3. Dokumente nach Metadaten filtern und löschen

Wenn du Metadaten beim Indexieren verwendet hast:

```python
# Alle Dokumente mit bestimmter Source löschen
collection.delete(where={"source": "old_document.pdf"})

# Nach mehreren Kriterien filtern
collection.delete(where={
    "$and": [
        {"source": {"$eq": "unwanted.pdf"}},
        {"type": {"$eq": "outdated"}}
    ]
})
```

### 4. Alle Dokumente anzeigen und selektiv löschen

Um zu sehen, was in der DB ist:

```python
# Alle Dokumente abrufen
results = collection.get()

print(f"Anzahl Dokumente: {len(results['ids'])}")
print("\nDokument IDs:")
for i, doc_id in enumerate(results['ids']):
    metadata = results['metadatas'][i] if results['metadatas'] else {}
    preview = results['documents'][i][:100] if results['documents'] else ""
    print(f"{doc_id}: {metadata} - {preview}...")
```

---

## Management Scripts

### CLI Script: manage_db.py

```python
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
```

**Nutzung:**

```bash
# Ausführbar machen
chmod +x manage_db.py

# Alle Dokumente anzeigen
./manage_db.py list

# Spezifische IDs löschen
./manage_db.py delete-ids --ids doc_1 doc_2 doc_3

# Nach Source löschen
./manage_db.py delete-source --source "old_document.pdf"

# Alles löschen
./manage_db.py clear
```

### Interaktives Script: interactive_delete.py

```python
#!/usr/bin/env python3
import chromadb

def interactive_delete():
    client = chromadb.PersistentClient(path="./chroma_db")
    collection = client.get_collection(name="documents")
    
    results = collection.get()
    
    if not results['ids']:
        print("Collection ist leer")
        return
    
    print(f"\n=== {len(results['ids'])} Dokumente gefunden ===\n")
    
    for i, doc_id in enumerate(results['ids'], 1):
        metadata = results['metadatas'][i-1] if results['metadatas'] else {}
        preview = results['documents'][i-1][:100] if results['documents'] else ""
        print(f"{i}. ID: {doc_id}")
        print(f"   Metadata: {metadata}")
        print(f"   Preview: {preview}...\n")
    
    choice = input("\nWelche Dokumente löschen? (Nummern mit Komma getrennt, 'all' für alle, 'q' abbrechen): ")
    
    if choice.lower() == 'q':
        print("Abgebrochen")
        return
    
    if choice.lower() == 'all':
        collection.delete(ids=results['ids'])
        print(f"✓ Alle {len(results['ids'])} Dokumente gelöscht")
        return
    
    try:
        indices = [int(x.strip()) - 1 for x in choice.split(',')]
        ids_to_delete = [results['ids'][i] for i in indices]
        collection.delete(ids=ids_to_delete)
        print(f"✓ {len(ids_to_delete)} Dokument(e) gelöscht")
    except (ValueError, IndexError):
        print("❌ Ungültige Eingabe")

if __name__ == "__main__":
    interactive_delete()
```

**Nutzung:**

```bash
chmod +x interactive_delete.py
./interactive_delete.py
```

---

## Best Practices

### 1. Metadaten beim Indexieren

Für zukünftige Verwaltung empfehle ich, beim Indexieren immer aussagekräftige Metadaten mitzugeben:

```python
from datetime import datetime

collection.add(
    documents=chunks,
    ids=[f"doc_{filename}_{i}" for i in range(len(chunks))],
    metadatas=[
        {
            "source": filename,
            "chunk_index": i,
            "timestamp": datetime.now().isoformat(),
            "content_type": "faq"  # oder "manual", "policy" etc.
        }
        for i in range(len(chunks))
    ]
)
```

So kannst du später gezielt löschen:

```python
# Alle FAQs löschen
collection.delete(where={"content_type": "faq"})

# Alle Dokumente vor bestimmtem Datum
collection.delete(where={"timestamp": {"$lt": "2024-01-01"}})

# Kombination mehrerer Filter
collection.delete(where={
    "$and": [
        {"content_type": "faq"},
        {"timestamp": {"$lt": "2024-01-01"}}
    ]
})
```

### 2. Dokumenten-Versioning

Implementiere ein Versioning-System:

```python
def add_document_with_version(collection, filename, chunks):
    """Fügt Dokument mit Version hinzu"""
    version = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    collection.add(
        documents=chunks,
        ids=[f"doc_{filename}_{version}_{i}" for i in range(len(chunks))],
        metadatas=[
            {
                "source": filename,
                "version": version,
                "chunk_index": i
            }
            for i in range(len(chunks))
        ]
    )
    
    return version

def delete_old_versions(collection, filename, keep_latest=1):
    """Löscht alte Versionen eines Dokuments"""
    results = collection.get(where={"source": filename})
    
    if not results['ids']:
        return
    
    # Gruppiere nach Version
    versions = {}
    for i, doc_id in enumerate(results['ids']):
        version = results['metadatas'][i]['version']
        if version not in versions:
            versions[version] = []
        versions[version].append(doc_id)
    
    # Sortiere Versionen und behalte nur die neuesten
    sorted_versions = sorted(versions.keys(), reverse=True)
    versions_to_delete = sorted_versions[keep_latest:]
    
    for version in versions_to_delete:
        collection.delete(ids=versions[version])
        print(f"✓ Version {version} gelöscht")
```

### 3. Backup vor großen Änderungen

```python
def backup_collection(collection, backup_path):
    """Erstellt ein Backup der Collection"""
    import json
    from pathlib import Path
    
    results = collection.get()
    
    backup_data = {
        "ids": results['ids'],
        "documents": results['documents'],
        "metadatas": results['metadatas'],
        "embeddings": results['embeddings']
    }
    
    Path(backup_path).parent.mkdir(parents=True, exist_ok=True)
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(backup_data, f, ensure_ascii=False, indent=2)
    
    print(f"✓ Backup erstellt: {backup_path}")

def restore_collection(collection, backup_path):
    """Stellt eine Collection aus einem Backup wieder her"""
    import json
    
    with open(backup_path, 'r', encoding='utf-8') as f:
        backup_data = json.load(f)
    
    collection.add(
        ids=backup_data['ids'],
        documents=backup_data['documents'],
        metadatas=backup_data['metadatas'],
        embeddings=backup_data['embeddings']
    )
    
    print(f"✓ Backup wiederhergestellt: {len(backup_data['ids'])} Dokumente")

# Verwendung
backup_collection(collection, "./backups/backup_20240101.json")
```

### 4. Health Check Script

```python
#!/usr/bin/env python3
import chromadb

def health_check():
    """Überprüft den Zustand der ChromaDB"""
    client = chromadb.PersistentClient(path="./chroma_db")
    
    try:
        collection = client.get_collection(name="documents")
        results = collection.get()
        
        print("=== ChromaDB Health Check ===")
        print(f"✓ Collection: documents")
        print(f"✓ Anzahl Dokumente: {len(results['ids'])}")
        
        # Prüfe Metadaten
        if results['metadatas']:
            sources = set()
            content_types = set()
            
            for metadata in results['metadatas']:
                if 'source' in metadata:
                    sources.add(metadata['source'])
                if 'content_type' in metadata:
                    content_types.add(metadata['content_type'])
            
            print(f"\nQuellen ({len(sources)}):")
            for source in sorted(sources):
                count = sum(1 for m in results['metadatas'] if m.get('source') == source)
                print(f"  - {source}: {count} chunks")
            
            if content_types:
                print(f"\nContent Types:")
                for ctype in sorted(content_types):
                    count = sum(1 for m in results['metadatas'] if m.get('content_type') == ctype)
                    print(f"  - {ctype}: {count} chunks")
        
        # Prüfe durchschnittliche Dokumentenlänge
        if results['documents']:
            avg_length = sum(len(doc) for doc in results['documents']) / len(results['documents'])
            print(f"\nDurchschnittliche Chunk-Länge: {avg_length:.0f} Zeichen")
        
        print("\n✓ Health Check erfolgreich")
        
    except Exception as e:
        print(f"❌ Fehler beim Health Check: {e}")

if __name__ == "__main__":
    health_check()
```

### 5. Zusammenfassung der Strategien

**Für Chatbot-Einschränkung:**
- Strikter System Prompt mit klaren Regeln
- Relevanz-Check vor der Antwort-Generierung
- Hoher Similarity-Threshold (>0.7)
- Answer Validation nach der Generierung
- Niedrige Temperature (0.2-0.3)
- Few-Shot Examples im Prompt

**Für ChromaDB Management:**
- Aussagekräftige Metadaten bei jedem Dokument
- Regelmäßige Backups vor großen Änderungen
- Versionierung für wichtige Dokumente
- Health Checks zur Überwachung
- Management Scripts für einfache Verwaltung

**ChromaDB Query-Operatoren:**
- `$eq`: Gleichheit
- `$ne`: Ungleichheit
- `$lt`: Kleiner als
- `$lte`: Kleiner oder gleich
- `$gt`: Größer als
- `$gte`: Größer oder gleich
- `$and`: Logisches UND
- `$or`: Logisches ODER

---

## Quick Reference

### Dokumente löschen

```bash
# Alle Dokumente auflisten
python manage_db.py list

# Nach IDs löschen
python manage_db.py delete-ids --ids doc_1 doc_2

# Nach Source löschen
python manage_db.py delete-source --source "old_file.pdf"

# Alles löschen
python manage_db.py clear
```

### Chatbot testen

```python
# Test mit irrelevanter Frage
response = chat(ChatRequest(question="Was ist die Hauptstadt von Frankreich?"))
# Erwartete Antwort: "Diese Frage bezieht sich nicht auf die verfügbaren Dokumente."

# Test mit relevanter Frage
response = chat(ChatRequest(question="Wie installiere ich das Produkt?"))
# Erwartete Antwort: Antwort basierend auf Dokumenten
```

### Health Check ausführen

```bash
python health_check.py
```

---

**Projekt Repository:** https://github.com/alexbenisch/local-ollama-chatbot

**Stand:** Dezember 2024
