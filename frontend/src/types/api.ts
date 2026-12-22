export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  vector_store: {
    healthy: boolean;
    indexed_chunks: number;
    detail: string;
  };
  embedding_model: {
    name: string;
    loaded: boolean;
  };
  llm: {
    healthy: boolean;
    provider: string;
    model: string;
    detail: string;
  };
}

export interface DocumentSummary {
  doc_id: string;
  filename: string;
  category: string;
  source_path: string;
  content_hash: string;
  chunk_count: number;
  is_synthetic: boolean;
}

export interface DocumentListResponse {
  total_documents: number;
  total_chunks: number;
  categories: Record<string, number>;
  documents: DocumentSummary[];
}

export interface IngestRequest {
  categories?: string[];
  force_reindex?: boolean;
}

export interface IngestResponse {
  status: string;
  scanned_files: number;
  ingested_documents: number;
  updated_documents: number;
  skipped_documents: number;
  failed_documents: number;
  chunks_created: number;
  chunks_removed: number;
  categories_processed: Record<string, number>;
  errors: Array<{ source_path: string; reason: string }>;
  skipped_details: Array<{ source_path: string; reason: string }>;
  duration_ms: number;
}

export interface RetrievalRequest {
  query: string;
  top_k?: number;
  category?: string;
  min_score?: number;
}

export interface RetrievedChunk {
  chunk_id: string;
  doc_id: string;
  filename: string;
  category: string;
  source_path: string;
  chunk_index: number;
  content: string;
  similarity_score: number;
  page: number | null;
  is_synthetic: boolean;
}

export interface RetrievalResponse {
  query: string;
  top_k: number;
  min_score: number;
  low_confidence: boolean;
  result_count: number;
  results: RetrievedChunk[];
  latency_ms: number;
}

export interface QueryRequest {
  query: string;
  top_k_per_category?: number;
  min_score?: number;
  include_mcp_context?: boolean;
}

export interface SourceReference {
  reference_id: string;
  filename: string;
  category: string;
  source_path: string;
  similarity_score: number;
  authority_weight: number;
  excerpt: string;
  is_synthetic: boolean;
}

export interface ConflictFlag {
  topic: string;
  summary: string;
  source_a: string;
  category_a: string;
  excerpt_a: string;
  source_b: string;
  category_b: string;
  excerpt_b: string;
  authoritative_category: string;
}

export interface MCPContextItem {
  reference_id: string;
  chunk_id: string;
  doc_id: string;
  filename: string;
  category: string;
  source_path: string;
  similarity_score: number;
  authority_weight: number;
  combined_score: number;
  content: string;
  is_synthetic: boolean;
}

export interface QueryResponse {
  query: string;
  answer: string;
  grounded: boolean;
  insufficient_context: boolean;
  model_used: string;
  detected_intent: string;
  categories_used: string[];
  sources: SourceReference[];
  conflicts_detected: ConflictFlag[];
  warnings: string[];
  mcp_context_preview: MCPContextItem[] | null;
  retrieval_latency_ms: number;
  generation_latency_ms: number;
  total_latency_ms: number;
}

export interface EvalItemResult {
  id: string;
  question: string;
  question_type: string;
  retrieved_sources: string[];
  retrieved_categories: string[];
  precision_at_k: number;
  recall_at_k: number;
  hit_rate: number;
  mrr: number;
  faithfulness: number | null;
  answer_relevance: number | null;
  context_relevance: number;
  latency_ms: number;
  error: string | null;
  generated_answer: string | null;
  conflict_detected: boolean;
  abstained_properly: boolean | null;
}

export interface EvaluationSummary {
  run_id: string;
  timestamp: string;
  k: number;
  total_questions: number;
  run_generation: boolean;
  model_used: string | null;
  avg_precision_at_k: number;
  avg_recall_at_k: number;
  hit_rate: number;
  mrr: number;
  chunk_mrr: number;
  avg_context_relevance: number;
  avg_faithfulness: number | null;
  avg_answer_relevance: number | null;
  conflict_precision: number;
  conflict_recall: number;
  conflict_f1: number;
  false_positive_conflicts: number;
  avg_latency_ms: number;
  error_rate: number;
  breakdown_by_type: Record<string, Record<string, number>>;
  items: EvalItemResult[];
}

export interface EvalRunRequest {
  k?: number;
  run_generation?: boolean;
  max_questions?: number;
}
