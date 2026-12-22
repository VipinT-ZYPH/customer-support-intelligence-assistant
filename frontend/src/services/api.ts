import type {
  DocumentListResponse,
  EvalRunRequest,
  EvaluationSummary,
  HealthResponse,
  IngestRequest,
  IngestResponse,
  QueryRequest,
  QueryResponse,
  RetrievalRequest,
  RetrievalResponse,
} from "../types/api";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000")
  .replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  init?: RequestInit,
  timeoutMs = 20_000,
): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;
      try {
        const payload = (await response.json()) as { detail?: unknown; error?: unknown };
        const detail = payload.detail ?? payload.error;
        if (typeof detail === "string") message = detail;
        else if (Array.isArray(detail)) message = detail.map((item) => item.msg).join(", ");
      } catch {
        // Keep the HTTP status message when the server does not return JSON.
      }
      throw new ApiError(message, response.status);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("The request timed out. Check the backend and try again.");
    }
    if (error instanceof TypeError) {
      throw new Error(`Could not reach the backend at ${API_BASE_URL}. Check that it is running and the URL is correct.`);
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}

const jsonPost = (body: object): RequestInit => ({
  method: "POST",
  body: JSON.stringify(body),
});

export const api = {
  getHealth: () => request<HealthResponse>("/health"),
  getDocuments: () => request<DocumentListResponse>("/documents"),
  ingest: (payload: IngestRequest = {}) =>
    request<IngestResponse>("/ingest", jsonPost(payload), 120_000),
  retrieve: (payload: RetrievalRequest) =>
    request<RetrievalResponse>("/retrieval", jsonPost(payload), 60_000),
  query: (payload: QueryRequest) =>
    request<QueryResponse>("/query", jsonPost(payload), 180_000),
  getEvaluation: () => request<EvaluationSummary>("/evaluation"),
  runEvaluation: (payload: EvalRunRequest = {}) =>
    request<EvaluationSummary>("/evaluation/run", jsonPost(payload), 180_000),
};

export { API_BASE_URL };
