# Customer Support Intelligence Assistant (RAG + MCP)

A modular, tested Retrieval-Augmented Generation (RAG) customer support backend built with **FastAPI**, **Sentence Transformers (`all-MiniLM-L6-v2`)**, **ChromaDB**, and **Ollama (`mistral:latest`)**, enhanced with an explicit **Multi-Contextual Prompting (MCP)** engine.

> **Synthetic Data Notice:** All sample documents in `data/` are generic and clearly tagged `[SYNTHETIC SAMPLE DATA]` for demonstration and testing purposes. No real company branding or proprietary policies are used.

## Features

- **Multi-category Knowledge Base Ingestion (`POST /ingest`):** Supports `.txt`, `.md`, and `.pdf` files across `manuals`, `troubleshooting`, `warranty`, `faqs`, and `support_policies`, with SHA-256 deduplication and incremental updates.
- **Configurable Preprocessing & Chunking:** Cleans formatting noise and splits documents into overlapping chunks (default: `1000` characters, `200` overlap) while preserving full source metadata.
- **Persistent Vector Store:** Stores normalized `all-MiniLM-L6-v2` embeddings in persistent ChromaDB (`chroma_db/`).
- **Explicit Multi-Contextual Prompting (MCP):**
  - Classifies query intent and adjusts category authority weights.
  - Retrieves separately across all 5 categories.
  - Deduplicates near-identical passages across sources.
  - Detects factual discrepancies (return window, phone support hours, replacement fees, warranty duration).
  - Surfaces missing-context notes and abstains on low-confidence queries.
- **Modular LLM Layer:** Uses local `mistral:latest` via Ollama behind an abstract `LLMProvider` interface.
- **Evaluation & Testing:** 32-question ground-truth dataset (`evaluation/dataset.json`) measuring Precision@K, Recall@K, Hit Rate, MRR, Context Relevance, Faithfulness, Answer Relevance, Latency, and Error Rate, plus Pytest unit and integration tests.

## Quick Start (Local)

```powershell
# 1. Copy environment template
Copy-Item .env.example .env

# 2. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Ensure Ollama is running with mistral:latest
ollama list

# 5. Start the FastAPI server
uvicorn app.main:app --reload
```

Open interactive API docs at `http://localhost:8000/docs`.

## Frontend (Local)

In a second terminal, install and start the React dashboard:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The frontend connects to `http://127.0.0.1:8000` by default; set `VITE_API_BASE_URL` in `frontend/.env` to override it. The backend allows local Vite origins on ports 5173 and 5174.

See [frontend/README.md](frontend/README.md) for frontend setup, architecture, and build details.

## API Endpoints

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/health` | Check API, ChromaDB, embedding model, and Ollama readiness |
| `GET` | `/documents` | List indexed documents and chunk counts by category |
| `POST` | `/ingest` | Ingest documents incrementally (`force_reindex` optional) |
| `POST` | `/retrieval` | Semantic search with similarity scores and metadata |
| `POST` | `/query` | Full RAG + MCP + LLM answer with citations and conflict warnings |
| `GET` | `/evaluation` | Retrieve the latest persisted evaluation report |
| `POST` | `/evaluation/run` | Run the 32-question evaluation dataset and save results |

## Running Tests

```powershell
pytest -v
```

## Docker (Requires Docker Desktop)

```bash
docker build -t support-intel-assistant .
docker run --rm -p 8000:8000 \
  -v $(pwd)/chroma_db:/app/chroma_db \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  support-intel-assistant
```

## Documentation

- [Architecture & MCP Design](docs/architecture.md)
- [AWS Deployment Plan](docs/aws_deployment_plan.md)
- [Presentation Outline & Interview Guide](docs/presentation_outline.md)

## Limitations & Future Improvements

- Conflict detection currently uses deterministic rule patterns; adding an NLI/LLM cross-check pass would catch subtler phrasing conflicts.
- CPU-only Mistral 7B inference takes several seconds per query; GPU hosting or a managed endpoint reduces latency.
- Future additions: hybrid BM25 + dense retrieval, cross-encoder reranking, and user authentication.
