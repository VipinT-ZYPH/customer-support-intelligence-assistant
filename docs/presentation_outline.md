# Capstone Presentation Outline & Interview Guide

## Slide Deck Outline (8–10 Slides)

1. **Title & Problem Statement** — Why generic LLMs hallucinate on customer support policies and why single-source lookup misses operational steps.
2. **Project Objective & Generic Scenario** — Answering multi-faceted support questions across manuals, troubleshooting guides, warranty terms, FAQs, and support policies.
3. **System Architecture** — End-to-end flow: Ingestion → Chunking → `all-MiniLM-L6-v2` → Persistent ChromaDB → MCP Engine → Ollama (`mistral:latest`) → FastAPI.
4. **Data Ingestion & Persistence** — PDF/TXT extraction, SHA-256 deduplication, incremental updates, and persistent ChromaDB storage.
5. **Multi-Contextual Prompting (MCP) Deep Dive** — Per-category retrieval, intent-based authority weights, near-duplicate removal, contradiction detection, and structured context assembly.
6. **Live Demo Walkthrough** — Show `/query` on the 8-month warranty question and a conflicting-policy question (14-day vs 30-day return window).
7. **Evaluation Methodology & Real Results** — Present actual Precision@K, Recall@K, Hit Rate, MRR, Context Relevance, Faithfulness, and Latency measured on the 32-question dataset.
8. **Testing, Docker & AWS Deployment Plan** — Pytest unit/integration coverage, `Dockerfile`, and ECS Fargate + Bedrock/EC2 architecture.
9. **Limitations & Future Improvements** — Hybrid BM25 + dense search, cross-encoder reranking, LLM-based conflict verification, streaming responses, and authentication.

## Key Technical Talking Points (Interview Prep)

- **Why MCP is not just renamed RAG:** Standard RAG retrieves one flat pool by cosine similarity. Our MCP component explicitly queries every category, re-weights results by query intent and source authority, deduplicates overlapping passages, detects concrete policy contradictions, and formats a citation-ready context with gap notes.
- **Why ChromaDB + `all-MiniLM-L6-v2`:** Fast CPU embeddings (~90 MB, 384-d) with zero external API cost and local persistent storage verified across restarts.
- **How hallucinations are controlled:** Strict grounding prompt, bracketed citations `[S1]`, low temperature (`0.1`), and automatic abstention when retrieval confidence falls below threshold.
- **Modularity:** `LLMProvider` abstracts generation so moving from local Ollama Mistral 7B to Amazon Bedrock or another provider requires one new subclass and a `.env` change.
