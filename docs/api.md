# API Reference

Base URL (local): `http://localhost:8000`
Interactive OpenAPI Docs: `http://localhost:8000/docs`

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Check API, persistent ChromaDB chunk count, embedding model status, and Ollama reachability. Returns `ok` or `degraded`. |
| `GET` | `/documents` | List all indexed documents with `doc_id`, `category`, `chunk_count`, `content_hash`, and `is_synthetic`. |
| `POST` | `/ingest` | Incrementally ingest `.txt`, `.md`, and `.pdf` documents from `data/`. Optional body: `{"categories": ["warranty"], "force_reindex": false}`. Returns `400` for invalid category names. |
| `POST` | `/retrieval` | Semantic search returning ranked chunks, cosine similarity scores (`0–1`), `low_confidence` flag, and `latency_ms`. |
| `POST` | `/query` | Full RAG + MCP + LLM answer generation. Returns grounded `answer`, inline citations `[S1]..[Sn]`, `sources`, `conflicts_detected`, `warnings`, `insufficient_context`, and latency breakdown. Set `"include_mcp_context": true` to inspect selected MCP context chunks (system prompts are never exposed). |
| `GET` | `/evaluation` | Return the latest persisted JSON evaluation report (`404` if none has run yet). |
| `POST` | `/evaluation/run` | Execute `evaluation/dataset.json` with configurable `k`, `run_generation`, and `max_questions`, and persist a timestamped report under `evaluation/results/`. |
