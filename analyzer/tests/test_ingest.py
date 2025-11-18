# tests/test_ingest.py
from app.ingest import chunk_text
def test_chunk():
    text = "\\n".join([f"line {i}" for i in range(50)])
    chunks = chunk_text(text, max_lines=20)
    assert len(chunks) == 3

