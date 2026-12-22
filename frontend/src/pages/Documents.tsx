import { useCallback, useEffect, useState } from "react";
import { BookOpen, CheckCircle2, FileText, RefreshCw, ScanSearch, TriangleAlert } from "lucide-react";
import { Button, Card, errorMessage, MetricCard, PageHeader, StateMessage } from "../components/ui";
import { api } from "../services/api";
import type { DocumentListResponse, IngestResponse } from "../types/api";

const categories = ["manuals", "troubleshooting", "warranty", "faqs", "support_policies"];

export function Documents() {
  const [data, setData] = useState<DocumentListResponse | null>(null);
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [ingesting, setIngesting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState<IngestResponse | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setData(await api.getDocuments()); }
    catch (requestError) { setError(errorMessage(requestError)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function ingest() {
    setIngesting(true);
    setError("");
    setNotice(null);
    try {
      const result = await api.ingest(category ? { categories: [category] } : {});
      setNotice(result);
      await load();
    } catch (requestError) {
      setError(errorMessage(requestError));
    } finally {
      setIngesting(false);
    }
  }

  return (
    <>
      <PageHeader eyebrow="Knowledge" title="Knowledge base" description="Review indexed support documents and scan the backend's configured folders for new or changed files." action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "animate-spin" : ""} /> Refresh</Button>} />
      {error && <div className="mb-5"><StateMessage kind="error" title="Knowledge base request failed" description={error} /></div>}
      {notice && <div className="mb-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4" role="status"><div className="flex gap-3"><CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-700" /><div><p className="text-sm font-semibold text-emerald-900">Ingestion finished · {notice.status}</p><p className="mt-1 text-sm text-emerald-800">Scanned {notice.scanned_files} files; indexed {notice.ingested_documents} new and {notice.updated_documents} updated documents; skipped {notice.skipped_documents}; failed {notice.failed_documents}. {notice.chunks_created} chunks created in {notice.duration_ms.toFixed(0)} ms.</p>{notice.errors.length > 0 && <ul className="mt-2 list-disc pl-5 text-xs text-rose-800">{notice.errors.map((item) => <li key={`${item.source_path}-${item.reason}`}>{item.source_path}: {item.reason}</li>)}</ul>}</div></div></div>}
      <div className="grid gap-4 sm:grid-cols-3">
        <MetricCard label="Indexed documents" value={data ? data.total_documents.toLocaleString() : "—"} detail="Available in vector store" icon={<BookOpen size={19} />} />
        <MetricCard label="Indexed chunks" value={data ? data.total_chunks.toLocaleString() : "—"} detail="Searchable passages" icon={<FileText size={19} />} tone="green" />
        <MetricCard label="Categories" value={data ? Object.keys(data.categories).length.toString() : "—"} detail="With indexed content" icon={<ScanSearch size={19} />} tone="slate" />
      </div>
      <Card className="mt-6 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-xl"><h2 className="text-sm font-semibold text-ink">Scan and ingest documents</h2><p className="mt-1 text-sm leading-5 text-muted">The backend scans <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">data/&lt;category&gt;</code> for PDF, TXT, and Markdown files. Add files to the backend folders before starting ingestion.</p></div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="sr-only" htmlFor="ingest-category">Category to ingest</label>
            <select id="ingest-category" className="form-select" value={category} onChange={(event) => setCategory(event.target.value)} disabled={ingesting}>
              <option value="">All categories</option>{categories.map((item) => <option value={item} key={item}>{item.replaceAll("_", " ")}</option>)}
            </select>
            <Button onClick={() => void ingest()} disabled={ingesting}><ScanSearch size={15} className={ingesting ? "animate-pulse" : ""} />{ingesting ? "Scanning…" : "Scan & ingest"}</Button>
          </div>
        </div>
        <p className="mt-4 flex items-start gap-2 border-t border-line pt-3 text-xs leading-5 text-muted"><TriangleAlert size={14} className="mt-0.5 shrink-0 text-amber-600" />This API triggers a server-side folder scan; it does not accept file uploads or delete indexed documents.</p>
      </Card>
      <Card className="mt-6 overflow-hidden">
        <div className="section-heading"><div><h2 className="section-title">Indexed documents</h2><p className="section-subtitle">{data ? `${data.documents.length} documents across ${Object.keys(data.categories).length} categories` : "Document metadata from the vector store"}</p></div></div>
        {loading && !data ? <div className="p-5"><StateMessage kind="loading" title="Loading indexed documents" description="Fetching document metadata from the backend." /></div> : data?.documents.length ? (
          <div className="overflow-x-auto">
            <table className="data-table"><thead><tr><th>Document</th><th>Category</th><th>Chunks</th><th>Source</th></tr></thead><tbody>
              {data.documents.map((document) => <tr key={document.doc_id}><td><div className="flex items-center gap-3"><div className="table-icon"><FileText size={16} /></div><div><p className="font-medium text-ink">{document.filename}</p><p className="mt-0.5 text-[11px] text-muted">{document.is_synthetic ? "Synthetic sample" : document.doc_id}</p></div></div></td><td><span className="category-chip">{document.category.replaceAll("_", " ")}</span></td><td className="tabular-nums">{document.chunk_count}</td><td className="max-w-[240px] truncate text-xs text-muted" title={document.source_path}>{document.source_path}</td></tr>)}
            </tbody></table>
          </div>
        ) : <div className="p-5"><StateMessage kind={loading ? "loading" : "empty"} title={loading ? "Loading documents" : "No indexed documents"} description={loading ? "Waiting for the document service." : "Place supported files in a category folder and run ingestion to add searchable knowledge."} /></div>}
      </Card>
      {data && Object.keys(data.categories).length > 0 && <div className="mt-5 flex flex-wrap gap-2">{Object.entries(data.categories).map(([name, count]) => <span className="rounded-full border border-line bg-white px-3 py-1.5 text-xs text-muted" key={name}>{name.replaceAll("_", " ")} <b className="ml-1 text-ink">{count}</b></span>)}</div>}
    </>
  );
}
