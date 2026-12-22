# Architecture & Multi-Contextual Prompting (MCP) Design

## 1. High-Level Architecture

The **Customer Support Intelligence Assistant** separates concerns into clean layers:

1. **API Layer (`app/api/`)** — FastAPI routes with Pydantic validation and typed responses.
2. **Orchestration Layer (`app/services/rag_pipeline.py`, `app/services/mcp.py`)** — Combines multi-category retrieval, authority weighting, deduplication, conflict detection, and abstention rules.
3. **Knowledge Layer (`app/services/ingestion.py`, `chunking.py`, `embeddings.py`, `vector_store.py`)** — Handles PDF/TXT extraction, SHA-256 content-hash deduplication, configurable overlapping chunking, `all-MiniLM-L6-v2` embeddings, and persistent ChromaDB storage.
4. **Generation Layer (`app/services/llm.py`)** — Abstract `LLMProvider` interface with an `OllamaProvider` implementation targeting local `mistral:latest`.
5. **Evaluation Layer (`app/services/evaluation.py`)** — Measures Precision@K, Recall@K, Hit Rate, MRR, Context Relevance, Faithfulness, Answer Relevance, Latency, and Error Rate.

## 2. Chunking Strategy

- **Default:** `chunk_size = 1000` characters, `chunk_overlap = 200` characters (configurable via `.env`).
- **Boundary-aware splitting:** Uses paragraph (`\n\n`), line (`\n`), sentence (`. `), and word boundaries via `RecursiveCharacterTextSplitter` (with an identical built-in fallback).
- **Rationale:** Support policies and troubleshooting procedures contain short structured rules (~300–800 characters per section). A 1,000-character chunk captures a complete policy rule or step sequence without diluting vector similarity, while a 200-character overlap preserves context across section boundaries.

## 3. Multi-Contextual Prompting (MCP) vs. Standard RAG

| Capability | Standard RAG | Our Explicit MCP Engine (`app/services/mcp.py`) |
| :--- | :--- | :--- |
| Candidate pool | Single global top-k search | Per-category retrieval across all 5 categories |
| Ranking | Pure cosine similarity | Blended score: `0.75 * similarity + 0.25 * authority_weight` |
| Authority awareness | None | Intent-adjusted category weights (e.g., `warranty` > `faqs`) |
| Deduplication | None | Normalized Jaccard + SequenceMatcher near-duplicate removal |
| Conflict handling | Ignored | Regex/claim contradiction detector flags return windows, fees, hours, and warranty durations |
| Missing context | Often hallucinates | Explicit coverage summary + low-confidence abstention |
| Prompt structure | Flat chunk concatenation | Reference-tagged (`[S1]..[Sn]`) structured context with conflict & coverage notes |

## 4. Guardrails & Grounding

- Low-confidence queries bypass the LLM and return a safe abstention response rather than fabricating policies.
- System instructions never leak in API responses (`include_mcp_context` only exposes retrieved excerpts and scores, never system prompts).
- All responses cite source references inline (`[S1]`, `[S2]`) and return structured `sources` metadata.
