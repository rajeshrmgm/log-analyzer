# analyzer/app/embeddings_store.py
import os
import faiss
import numpy as np
import sqlite3
import pickle
import threading
from pathlib import Path
from ollama import Client

ollama = Client(host=os.environ.get("OLLAMA_HOST","http://localhost:11434"))
EMB_MODEL = os.environ.get("OLLAMA_EMBED_MODEL","nomic-embed-text")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

VEC_FILE = DATA_DIR / "faiss.index"
MAP_FILE = DATA_DIR / "faiss_map.pkl"
META_DB = DATA_DIR / "meta.db"

if not DATA_DIR.exists():
    raise RuntimeError(f"DATA_DIR does not exist: {DATA_DIR}")

print("Using SQLite DB at:", META_DB)
print("Writable?", os.access(DATA_DIR, os.W_OK))

# SQLite for text chunks
_conn = sqlite3.connect(str(META_DB), check_same_thread=False)
_conn.execute("""
CREATE TABLE IF NOT EXISTS chunks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    ts INTEGER DEFAULT (strftime('%s','now'))
)
""")
_conn.commit()

# FAISS
_index = None
_DIM = None
_lock = threading.Lock()

# Mapping: FAISS vector index → SQLite chunk_id
# Example: map[0] = 13  → FAISS #0 corresponds to DB id 13
if MAP_FILE.exists():
    faiss_map = pickle.load(open(MAP_FILE, "rb"))
else:
    faiss_map = []

def _load_index():
    global _index, _DIM
    if VEC_FILE.exists():
        try:
            _index = faiss.read_index(str(VEC_FILE))
            _DIM = _index.d
            return
        except Exception:
            pass
    _index = None
    _DIM = None

_load_index()

# -------------------- Embeddings --------------------

def _ollama_embed_batch(texts):
    """Compute normalized embeddings via Ollama."""
    embs = []
    for t in texts:
        r = ollama.embeddings(model=EMB_MODEL, prompt=t)
        vec = np.array(r["embedding"], dtype="float32")
        vec /= np.linalg.norm(vec)
        embs.append(vec)
    return embs

# -------------------- UPSERT --------------------

def upsert_chunks_sync(chunks):
    """Runs inside a thread. Saves text → embeds → FAISS insert → map."""
    global _index, _DIM

    if not chunks:
        return

    # 1. Insert text into SQLite
    cur = _conn.cursor()
    chunk_ids = []
    for c in chunks:
        cur.execute("INSERT INTO chunks (text) VALUES (?)", (c,))
        chunk_ids.append(cur.lastrowid)
    _conn.commit()

    # 2. Embed
    embs = _ollama_embed_batch(chunks)
    vecs = np.vstack(embs).astype("float32")

    # 3. Ensure FAISS index exists
    with _lock:
        if _index is None:
            _DIM = vecs.shape[1]
            _index = faiss.IndexFlatIP(_DIM)

        # 4. Add vectors
        _index.add(vecs)

        # 5. Update FAISS → SQLite mapping
        faiss_map.extend(chunk_ids)

        # 6. Persist
        faiss.write_index(_index, str(VEC_FILE))
        pickle.dump(faiss_map, open(MAP_FILE, "wb"))

def async_upsert_chunks(chunks):
    threading.Thread(target=upsert_chunks_sync, args=(chunks,), daemon=True).start()

# -------------------- QUERY --------------------

def query_knn_sync(query, k=4):
    """Synchronous KNN search."""
    if _index is None or len(faiss_map) == 0:
        return []

    # embed query
    r = ollama.embeddings(model=EMB_MODEL, prompt=query)
    qvec = np.array(r["embedding"], dtype="float32")
    qvec /= np.linalg.norm(qvec)

    D, I = _index.search(qvec.reshape(1, -1), k)

    results = []
    for score, idx in zip(D[0], I[0]):
        if idx < len(faiss_map):
            chunk_id = faiss_map[idx]
            row = _conn.execute("SELECT text FROM chunks WHERE id=?", (chunk_id,)).fetchone()
            if row:
                results.append({
                    "score": float(score),
                    "text": row[0]
                })
    return results

async def async_query_knn(query, k=4):
    import asyncio
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: query_knn_sync(query, k))
