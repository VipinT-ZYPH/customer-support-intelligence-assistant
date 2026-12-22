# Evaluation Methodology & Actual Results

## 1. Dataset (`evaluation/dataset.json`)

32 ground-truth customer-support questions across 5 categories:
- `single_source` (8)
- `multi_source` (8)
- `conflict` (4)
- `missing_info` (6)
- `policy_interpretation` (6)

## 2. Actual Measured Results — Retrieval + MCP (`run_id: 3a843cb5`, `k=5`)

All numbers below were measured directly against persistent ChromaDB (`chroma_db/`) with `all-MiniLM-L6-v2` embeddings and the tuned MCP conflict detector:

| Metric | Measured Value |
| :--- | :--- |
| **Precision@5** | `0.3077` *(single-source ceiling with 1 expected doc is `0.20`)* |
| **Recall@5** | `0.8814` |
| **Hit Rate** | `0.9615` |
| **MRR** | `0.9038` |
| **Avg Context Relevance** | `0.4834` |
| **Error Rate** | `0.0` |

### Breakdown by Question Type

| Type | Count | P@5 | R@5 | Hit Rate | MRR | Context Rel | Conflict Flag Rate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `single_source` | 8 | 0.20 | 1.00 | 1.00 | 0.875 | 0.4525 | 0.125 *(down from 0.50)* |
| `multi_source` | 8 | 0.375 | 0.7188 | 0.875 | 0.8125 | 0.5299 | 0.25 *(down from 0.875)* |
| `conflict` | 4 | 0.40 | 0.9167 | 1.00 | 1.00 | 0.5067 | 0.75 |
| `policy_interpretation` | 6 | 0.30 | 0.9167 | 1.00 | 1.00 | 0.5744 | 0.1667 *(down from 0.8333)* |
| `missing_info` | 6 | — | — | — | — | 0.3563 | 0.1667 *(down from 0.50)* |

## 3. Live End-to-End Generation Smoke Test (`mistral:latest` via Ollama, CPU)

Query: *"My printer has stopped working. I purchased it eight months ago. Can I get it repaired under warranty?"*

- **Detected intent:** `warranty_claim`
- **Categories used:** `warranty`, `support_policies`, `troubleshooting`, `faqs`, `manuals` (all 5)
- **Retrieval + MCP latency:** `142.49 ms`
- **Mistral 7B CPU generation latency:** `80,413.86 ms` (~80.4 s)
- **Total latency:** `80,556.46 ms`
- **Citations verified:** `[S1]` (warranty), `[S3]` (support policies), `[S5]` (troubleshooting), `[S6]` (FAQs)

> Running full 32-question generation evaluation (`run_generation: true`) on CPU with Mistral 7B is supported via `POST /evaluation/run` but takes roughly 35–45 minutes on CPU-only hardware; GPU hosting (e.g., EC2 `g5.xlarge` or Amazon Bedrock) is recommended for full generation benchmarks.
