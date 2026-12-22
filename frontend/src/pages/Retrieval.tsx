import { useState } from "react";
import type { FormEvent } from "react";
import { Clock3, FileSearch, Search, SlidersHorizontal } from "lucide-react";
import { Button, Card, errorMessage, PageHeader, StateMessage } from "../components/ui";
import { api } from "../services/api";
import type { RetrievalResponse } from "../types/api";

const categories = ["manuals", "troubleshooting", "warranty", "faqs", "support_policies"];

export function Retrieval() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState("5");
  const [category, setCategory] = useState("");
  const [result, setResult] = useState<RetrievalResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.retrieve({ query: query.trim(), top_k: Number(topK), ...(category ? { category } : {}) }));
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally { setLoading(false); }
  }

  return (
    <>
      <PageHeader eyebrow="RAG pipeline" title="Retrieval inspector" description="Explore the passages selected by semantic search before answer generation." />
      <Card className="p-5">
        <form onSubmit={(event) => void submit(event)}>
          <label htmlFor="retrieval-query" className="mb-2 block text-sm font-medium text-ink">Customer query</label>
          <textarea id="retrieval-query" className="form-textarea min-h-[100px]" placeholder="Enter a support question to inspect matching evidence…" value={query} onChange={(event) => setQuery(event.target.value)} maxLength={2000} minLength={2} required />
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <div><label htmlFor="retrieval-top-k" className="mb-1.5 block text-xs font-medium text-muted">Results</label><select id="retrieval-top-k" className="form-select" value={topK} onChange={(event) => setTopK(event.target.value)}>{[3, 5, 10, 15, 25].map((n) => <option key={n}>{n}</option>)}</select></div>
            <div><label htmlFor="retrieval-category" className="mb-1.5 block text-xs font-medium text-muted">Category filter</label><select id="retrieval-category" className="form-select min-w-[190px]" value={category} onChange={(event) => setCategory(event.target.value)}><option value="">All categories</option>{categories.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}</select></div>
            <Button type="submit" disabled={loading || query.trim().length < 2}><Search size={16} />{loading ? "Searching…" : "Inspect retrieval"}</Button>
          </div>
        </form>
      </Card>
      {error && <div className="mt-5"><StateMessage kind="error" title="Retrieval request failed" description={error} /></div>}
      {result && <>
        <div className="mb-4 mt-6 flex flex-wrap items-center justify-between gap-3"><div><h2 className="text-base font-semibold text-ink">Retrieved evidence</h2><p className="mt-1 text-sm text-muted">Query: “{result.query}”</p></div><div className="flex flex-wrap gap-2"><span className="result-stat"><FileSearch size={14} />{result.result_count} results</span><span className="result-stat"><Clock3 size={14} />{result.latency_ms.toFixed(0)} ms</span>{result.low_confidence && <span className="result-stat result-warning"><SlidersHorizontal size={13} />Low confidence</span>}</div></div>
        {result.results.length ? <div className="space-y-3">{result.results.map((chunk, index) => <Card className="overflow-hidden" key={chunk.chunk_id}>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-3">
            <div className="flex min-w-0 items-center gap-3"><span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-xs font-semibold text-brand">{index + 1}</span><div className="min-w-0"><p className="truncate text-sm font-semibold text-ink">{chunk.filename}</p><p className="mt-0.5 text-[11px] text-muted">{chunk.source_path} · Chunk {chunk.chunk_index + 1}{chunk.page != null ? ` · Page ${chunk.page}` : ""}</p></div></div>
            <div className="flex items-center gap-3"><span className="category-chip">{chunk.category.replaceAll("_", " ")}</span><div className="text-right"><p className="text-sm font-semibold tabular-nums text-ink">{(chunk.similarity_score * 100).toFixed(1)}%</p><p className="text-[10px] text-muted">similarity</p></div></div>
          </div>
          <div className="p-5"><div className="mb-3 h-1.5 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-brand" style={{ width: `${Math.min(100, Math.max(0, chunk.similarity_score * 100))}%` }} /></div><p className="whitespace-pre-wrap text-sm leading-6 text-slate-700">{chunk.content}</p></div>
        </Card>)}</div> : <Card className="p-5"><StateMessage title="No matching evidence found" description="Try a different query, broaden the category filter, or confirm that documents have been indexed." /></Card>}
      </>}
      {!result && !loading && !error && <div className="mt-6 rounded-xl border border-dashed border-slate-300 bg-white/60 px-6 py-10 text-center"><div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-500"><Search size={20} /></div><p className="mt-3 text-sm font-medium text-ink">Start with a customer question</p><p className="mt-1 text-xs text-muted">The backend will return relevant chunks, provenance, and similarity scores.</p></div>}
    </>
  );
}
