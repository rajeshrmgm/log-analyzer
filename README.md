# AI Log Analyzer — Full Project (Working UI)

This archive contains a working end-to-end demo with:
- log-producer (Spring Boot) — emits sample logs (port 8081)
- analyzer (FastAPI + embeddings + FAISS fallback) — ingests logs and queries LLM (port 8000)
- ui (Vite + React) — working frontend (port 3000)

Quick start (Docker):
1. Copy `.env.example` to `.env` and set `OPENAI_API_KEY`.
2. Run: `docker-compose up --build`
3. Open UI: http://localhost:3000
4. Ingest sample logs via UI or curl, then ask queries.

Notes:
- The UI Dockerfile forces Node temp dir inside the container to avoid macOS /var/folders issues.
- FAISS may fail to build on some platforms; see analyzer/README_FAISS.md for Annoy alternative.

                 ┌────────────────┐
                 │  Log Sources   │
                 │  (File, Loki,  │
                 │   CloudWatch)  │
                 └───────┬────────┘
                         |
             (1) Ingestion & Parsing
                         |
       ┌─────────────────▼──────────────────┐
       │    Log Normalizer / Preprocessor   │
       │  - Timestamp extraction            │
       │  - Field parsing                   │
       │  - Stacktrace detection            │
       │  - JSON/plain text normalization   │
       └─────────────────┬──────────────────┘
                         |
             (2) Feature Extraction
                         |
       ┌─────────────────▼────────────────────────┐
       │      Embedding + Chunking Layer          │
       │  - Convert logs to vector embeddings     │
       │  - Chunk large logs into searchable      │
       │    sections                              │
       └─────────────────┬────────────────────────┘
                         |
          (3) Vector Database / Log Store
                         |
       ┌─────────────────▼───────────────────┐
       │      Retrieval Engine (RAG)         │
       │  - Find relevant logs for a query   │
       │  - Rank by severity, recency, freq  │
       └─────────────────┬───────────────────┘
                         |
                 (4) AI Reasoning Layer
                         |
       ┌─────────────────▼───────────────────┐
       │     LLM Problem Analyzer            │
       │  - Root cause analysis              │
       │  - Summarization of logs            │
       │  - Suggest remediation steps        │
       └─────────────────┬───────────────────┘
                         |
                   (5) UI / Chat
