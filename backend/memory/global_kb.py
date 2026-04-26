import os
from typing import Dict, Any, List
from datetime import datetime, timedelta
import chromadb

# Ensure ChromaDB data is stored persistently in the backend directory
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "chroma_db")
os.makedirs(DB_PATH, exist_ok=True)

client = chromadb.PersistentClient(path=DB_PATH)
collection = client.get_or_create_collection(name="global_rag_kb")


def add_to_global_kb(experiences: List[Dict[str, Any]]) -> None:
    """Add a list of extracted experiences to the Global RAG KB."""
    if not experiences:
        return
        
    ids = []
    documents = []
    metadatas = []
    
    for exp in experiences:
        # Assuming experience format from AGENTS.md
        exp_id = exp.get("experience_id", str(hash(exp.get("content", exp.get("rule", "")))))
        
        # Determine the text to embed
        trigger = exp.get("trigger", "")
        rule = exp.get("rule", "")
        content = exp.get("content", "")
        
        doc_text = content if content else f"Trigger: {trigger}\nInsight: {rule}"
        
        ids.append(exp_id)
        documents.append(doc_text)
        
        # Filter metadata to only include strings, numbers, or booleans.
        # Flatten source session ids so rollback can target the provenance source.
        safe_meta = {}
        for k, v in exp.items():
            if isinstance(v, (str, int, float, bool)):
                safe_meta[k] = v
        if "source_session_ids" in exp and isinstance(exp["source_session_ids"], list):
            safe_meta["source_session_ids"] = "|".join([str(i) for i in exp["source_session_ids"]])
        elif "provenance" in exp and isinstance(exp["provenance"], dict):
            session_ids = exp["provenance"].get("session_ids", [])
            if isinstance(session_ids, list):
                safe_meta["source_session_ids"] = "|".join([str(i) for i in session_ids])
        safe_meta.setdefault("memory_weight", 1.0)
        safe_meta.setdefault("last_hit_at", datetime.utcnow().isoformat())
        metadatas.append(safe_meta)
        
    collection.upsert(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )


def search_global_kb(query: str, k: int = 3) -> List[Dict[str, Any]]:
    """Retrieve the top_k most relevant experiences from the Global RAG KB."""
    if not query.strip() or collection.count() == 0:
        return []
        
    results = collection.query(
        query_texts=[query],
        n_results=min(k, collection.count())
    )
    
    retrieved = []
    if results and results["documents"] and results["documents"][0]:
        docs = results["documents"][0]
        metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)
        
        for doc, meta in zip(docs, metas):
            retrieved.append({
                "content": doc,
                **meta
            })
            
    return retrieved


def clear_global_kb() -> None:
    """Clear all documents in the collection (useful for testing)."""
    try:
        client.delete_collection("global_rag_kb")
        global collection
        collection = client.create_collection("global_rag_kb")
    except Exception:
        pass


def get_all_global_kb_entries() -> List[Dict[str, Any]]:
    """Return all KB entries with id/content/metadata."""
    results = collection.get(include=["documents", "metadatas"])
    ids = results.get("ids", [])
    docs = results.get("documents", [])
    metas = results.get("metadatas", [])
    entries = []
    for idx, doc, meta in zip(ids, docs, metas):
        entries.append({"id": idx, "content": doc, "metadata": meta or {}})
    return entries


def rollback_by_session_id(session_id: str) -> int:
    """Delete all KB entries that contain the target source session id."""
    if not session_id:
        return 0
    entries = get_all_global_kb_entries()
    delete_ids: List[str] = []
    for item in entries:
        source_ids = str(item.get("metadata", {}).get("source_session_ids", ""))
        if session_id in source_ids.split("|"):
            delete_ids.append(item["id"])
    if delete_ids:
        collection.delete(ids=delete_ids)
    return len(delete_ids)


def apply_memory_decay(
    idle_days: int = 30,
    decay_factor: float = 0.9,
    now: datetime | None = None,
) -> int:
    """Apply weight decay to stale memories that were not hit recently."""
    now = now or datetime.utcnow()
    cutoff = now - timedelta(days=idle_days)
    entries = get_all_global_kb_entries()
    updated = 0
    for item in entries:
        metadata = item.get("metadata", {})
        last_hit_at = metadata.get("last_hit_at")
        try:
            hit_time = datetime.fromisoformat(str(last_hit_at))
        except Exception:
            continue
        if hit_time <= cutoff:
            weight = float(metadata.get("memory_weight", 1.0))
            new_weight = round(weight * decay_factor, 6)
            metadata["memory_weight"] = new_weight
            collection.upsert(
                ids=[item["id"]],
                documents=[item.get("content", "")],
                metadatas=[metadata],
            )
            updated += 1
    return updated
