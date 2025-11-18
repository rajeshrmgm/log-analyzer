# analyzer/app/ingest.py
import re

def redact_text(text: str) -> str:
    # basic PII redaction: emails, IPs, credit-card-like numbers
    text = re.sub(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", "[REDACTED_EMAIL]", text)
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", "[REDACTED_IP]", text)
    text = re.sub(r"\b(?:\d[ -]*?){13,19}\b", "[REDACTED_CC]", text)
    return text

def chunk_text(text: str, max_lines=30):
    lines = text.splitlines()
    chunks = []
    cur = []
    for ln in lines:
        cur.append(ln)
        if len(cur) >= max_lines or ln.strip()=="":
            chunks.append("\n".join(cur).strip())
            cur=[]
    if cur:
        chunks.append("\n".join(cur).strip())
    return [c for c in chunks if c]
