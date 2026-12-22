import { useCallback, useEffect, useState } from "react";
import { ArrowRight, BookOpen, Clock3, Layers3, RefreshCw, ShieldCheck, Sparkles } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Button, Card, errorMessage, formatDate, MetricCard, PageHeader, percent, StateMessage } from "../components/ui";
import type { DocumentListResponse, EvaluationSummary, HealthResponse } from "../types/api";
import { api } from "../services/api";
import type { PageId } from "../components/Sidebar";

const COLORS = ["#3569d4", "#7296e4", "#9eb5ec", "#c5d3f2", "#e0e8f7"];

export function Overview({ onNavigate }: { onNavigate: (page: PageId) => void }) {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [documents, setDocuments] = useState<DocumentListResponse | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    const [healthResult, docsResult, evalResult] = await Promise.allSettled([
      api.getHealth(),
      api.getDocuments(),
      api.getEvaluation(),
    ]);
    setHealth(healthResult.status === "fulfilled" ? healthResult.value : null);
    setDocuments(docsResult.status === "fulfilled" ? docsResult.value : null);
    setEvaluation(evalResult.status === "fulfilled" ? evalResult.value : null);
    const failures = [healthResult, docsResult].filter((result) => result.status === "rejected");
    if (failures.length) setError(errorMessage((failures[0] as PromiseRejectedResult).reason));
    setLoading(false);
  }, []);

  useEffect(() => { void load(); }, [load]);

  const categoryData = documents
    ? Object.entries(documents.categories).map(([name, value]) => ({ name: name.replaceAll("_", " "), value }))
    : [];
  const reportMetrics = evaluation
    ? [
        { label: "Precision@5", value: percent(evaluation.avg_precision_at_k) },
        { label: "Recall@5", value: percent(evaluation.avg_recall_at_k) },
        { label: "Hit rate", value: percent(evaluation.hit_rate) },
        { label: "MRR", value: evaluation.mrr.toFixed(3) },
      ]
    : [];

  return (
    <>
      <PageHeader
        eyebrow="Workspace"
        title="Overview"
        description="A live view of your customer support knowledge and assistant readiness."
        action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "animate-spin" : ""} /> Refresh data</Button>}
      />
      {error && <div className="mb-5"><StateMessage kind="error" title="Some workspace data could not be loaded" description={error} /></div>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Indexed documents" value={documents ? documents.total_documents.toLocaleString() : "—"} detail={documents ? `${documents.total_chunks.toLocaleString()} indexed chunks` : "Unavailable"} icon={<BookOpen size={19} />} />
        <MetricCard label="Vector database" value={health ? health.vector_store.healthy ? "Ready" : "Degraded" : "—"} detail={health ? `${health.vector_store.indexed_chunks.toLocaleString()} chunks in ChromaDB` : "Status unavailable"} icon={<Layers3 size={19} />} tone={health?.vector_store.healthy ? "green" : "amber"} />
        <MetricCard label="Embedding model" value={health ? health.embedding_model.loaded ? "Loaded" : "Not loaded" : "—"} detail={health?.embedding_model.name ?? "Status unavailable"} icon={<Sparkles size={19} />} tone={health?.embedding_model.loaded ? "green" : "slate"} />
        <MetricCard label="Assistant service" value={health ? health.status === "ok" ? "Operational" : "Degraded" : "—"} detail={health?.llm.model ?? "Status unavailable"} icon={<ShieldCheck size={19} />} tone={health?.status === "ok" ? "green" : "amber"} />
      </div>

      <div className="mt-6 grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Card className="overflow-hidden">
          <div className="section-heading">
            <div><h2 className="section-title">Latest evaluation</h2><p className="section-subtitle">Most recent persisted backend report</p></div>
            <button type="button" className="text-link" onClick={() => onNavigate("evaluation")}>Open evaluation <ArrowRight size={14} /></button>
          </div>
          {loading && !evaluation ? <div className="p-5"><StateMessage kind="loading" title="Loading evaluation" description="Checking for the latest report." /></div> : evaluation ? (
            <div className="p-5 pt-4">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-canvas px-4 py-3">
                <div><p className="text-sm font-medium text-ink">{evaluation.total_questions} questions evaluated</p><p className="mt-1 text-xs text-muted">Run {evaluation.run_id.slice(0, 12)} · k={evaluation.k}</p></div>
                <div className="flex items-center gap-1.5 text-xs text-muted"><Clock3 size={14} />{formatDate(evaluation.timestamp)}</div>
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {reportMetrics.map((metric) => <div key={metric.label} className="rounded-lg border border-line p-3"><p className="text-xs text-muted">{metric.label}</p><p className="mt-2 text-lg font-semibold text-ink">{metric.value}</p></div>)}
              </div>
              <p className="mt-4 text-xs text-muted">Average retrieval latency: {evaluation.avg_latency_ms.toFixed(0)} ms</p>
            </div>
          ) : <div className="p-5"><StateMessage title="No evaluation report yet" description="Run an evaluation to see measured retrieval performance here." /></div>}
        </Card>
        <Card>
          <div className="section-heading"><div><h2 className="section-title">Knowledge distribution</h2><p className="section-subtitle">Indexed document count by category</p></div></div>
          {categoryData.length ? (
            <div className="flex flex-col items-center gap-2 px-4 pb-5 sm:flex-row">
              <div className="h-[180px] w-full sm:w-1/2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart><Pie data={categoryData} dataKey="value" nameKey="name" innerRadius={49} outerRadius={73} paddingAngle={3} stroke="none">{categoryData.map((item, index) => <Cell key={item.name} fill={COLORS[index % COLORS.length]} />)}</Pie><Tooltip formatter={(value) => [`${value} documents`, "Indexed"]} /></PieChart>
                </ResponsiveContainer>
              </div>
              <div className="w-full space-y-2 sm:w-1/2">
                {categoryData.map((item, index) => <div className="flex items-center justify-between gap-2 text-xs" key={item.name}><span className="flex items-center gap-2 text-muted"><i className="h-2 w-2 rounded-full" style={{ backgroundColor: COLORS[index % COLORS.length] }} />{item.name}</span><span className="font-medium text-ink">{item.value}</span></div>)}
              </div>
            </div>
          ) : <div className="p-5"><StateMessage kind={loading ? "loading" : "empty"} title={loading ? "Loading knowledge base" : "No category data"} description={loading ? "Retrieving indexed document counts." : "Document categories appear after the backend responds."} /></div>}
        </Card>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        {[
          { title: "Ask the support assistant", copy: "Get grounded answers with source citations.", page: "chat" as const, label: "Open chat" },
          { title: "Inspect retrieval", copy: "See which evidence matches a customer query.", page: "retrieval" as const, label: "Inspect evidence" },
          { title: "Manage knowledge", copy: "Review indexed documents and run ingestion.", page: "documents" as const, label: "View documents" },
        ].map((item) => <Card className="p-5" key={item.page}><h3 className="text-sm font-semibold text-ink">{item.title}</h3><p className="mt-1.5 min-h-10 text-sm leading-5 text-muted">{item.copy}</p><button className="text-link mt-3" type="button" onClick={() => onNavigate(item.page)}>{item.label}<ArrowRight size={14} /></button></Card>)}
      </div>
    </>
  );
}
