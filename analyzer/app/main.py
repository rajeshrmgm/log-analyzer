# analyzer/app/main.py
import os
import asyncio
import logging
import json
import time
import httpx
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from prometheus_client import start_http_server, Counter, Histogram
from cachetools import TTLCache
from ollama import Client
from .ingest import chunk_text, redact_text
from .embeddings_store import async_upsert_chunks, async_query_knn
from .prompt_templates import build_prompt_from_template, load_template
from tenacity import retry, stop_after_attempt, wait_fixed
from starlette.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

# ---------------------
# Logging
# ---------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("analyzer")

# ---------------------
# Metrics (Prometheus)
# ---------------------
start_http_server(8002)  # exposes metrics on :8002/
REQ_COUNTER = Counter("analyzer_requests_total", "Total requests", ["path","method","status"])
REQ_LATENCY = Histogram("analyzer_request_latency_seconds", "Request latency", ["path"])

# ---------------------
# Cache for recent queries
# ---------------------
QUERY_CACHE = TTLCache(maxsize=1024, ttl=300)  # 5 min cache

# ---------------------
# Ollama client
# ---------------------
ollama = Client(host=os.environ.get("OLLAMA_HOST","http://localhost:11434"))
CHAT_MODEL = os.environ.get("OLLAMA_CHAT_MODEL","llama3")

# ---------------------
# FastAPI app
# ---------------------
app = FastAPI(title="AI Log Analyzer - Optimized")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------
# Rate-limiting middleware
# ---------------------
class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_per_min=120):
        super().__init__(app)
        self.max_per_min = max_per_min
        self.clients = {}  # {ip: (count, window_start_ts)}

    async def dispatch(self, request: Request, call_next):
        ip = request.client.host
        now = int(time.time())
        window = now // 60
        count, w = self.clients.get(ip, (0, window))
        if w != window:
            count = 0
            w = window
        count += 1
        self.clients[ip] = (count, w)
        if count > self.max_per_min:
            REQ_COUNTER.labels(path=str(request.url.path), method=request.method, status="429").inc()
            return JSONResponse(status_code=429, content={"detail":"rate limit exceeded"})
        start = time.time()
        resp = await call_next(request)
        REQ_LATENCY.labels(path=str(request.url.path)).observe(time.time()-start)
        REQ_COUNTER.labels(path=str(request.url.path), method=request.method, status=str(resp.status_code)).inc()
        return resp

app.add_middleware(RateLimitMiddleware)

# ---------------------
# Request schemas
# ---------------------
class QueryReq(BaseModel):
    question: str
    top_k: int = 4

# ---------------------
# Endpoints
# ---------------------

@app.post("/ingest_file")
async def ingest_file(file: UploadFile = File(...), background: BackgroundTasks = None):
    """
    Ingest a log file, chunk it, and schedule embedding/upsert in background.
    """
    contents = await file.read()
    text = contents.decode("utf-8", errors="ignore")
    text = redact_text(text)  # remove PII
    chunks = chunk_text(text, max_lines=30)
    background.add_task(async_upsert_chunks, chunks)
    return {"chunks": len(chunks)}


@app.post("/query")
async def query(req: QueryReq):
    """
    Query logs: retrieve relevant chunks via vector search and generate LLM answer.
    """
    # 1. Check cache
    if req.question in QUERY_CACHE:
        return {
            "answer": QUERY_CACHE[req.question]["answer"],
            "evidence": QUERY_CACHE[req.question]["evidence"]
        }

    # 2. Vector search
    hits = await async_query_knn(req.question, k=req.top_k)
    if not hits:
        return {"answer": "No relevant logs found.", "evidence": []}

    # 3. Build prompt using optimized template
    template = load_template("prompts/solr_spring_prompt.txt")
    prompt = build_prompt_from_template(template, req.question, hits)
    print("Prompt being sent to Ollama:\n", prompt)
    # 4. Ask LLM (with streaming-safe JSON)
    answer = await ask_ollama_chat(prompt)

    # 5. Cache result
    QUERY_CACHE[req.question] = {"answer": answer, "evidence": hits}

    return {"answer": answer.strip(), "evidence": hits}


# ---------------------
# LLM call with retry and streaming
# ---------------------
@retry(stop=stop_after_attempt(3), wait=wait_fixed(1))
async def ask_ollama_chat(prompt: str):
    import httpx
    answer = ""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            "http://localhost:11434/api/chat",
            json={
                "model": CHAT_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "stream": True
            }
        )

        async for line in response.aiter_lines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if "message" in obj and "content" in obj["message"]:
                    answer += obj["message"]["content"]
            except Exception:
                pass  # ignore partial chunks
    return answer


@app.get("/health")
async def health():
    return {"status": "ok"}
