import { useCallback, useEffect, useState } from "react";
import { Activity, Box, Brain, Cpu, RefreshCw, Server } from "lucide-react";
import { Button, Card, errorMessage, PageHeader, StateMessage } from "../components/ui";
import { api } from "../services/api";
import type { HealthResponse } from "../types/api";

function StatusMark({ good, label }: { good: boolean; label: string }) {
  return <span className={`health-status ${good ? "health-good" : "health-bad"}`}><i />{label}</span>;
}

export function Health() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setHealth(await api.getHealth()); }
    catch (requestError) { setError(errorMessage(requestError)); setHealth(null); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const components = health ? [
    { title: "FastAPI backend", subtitle: `${health.app_name} · ${health.environment}`, detail: "Health endpoint responded successfully.", good: true, icon: Server },
    { title: "ChromaDB vector store", subtitle: `${health.vector_store.indexed_chunks.toLocaleString()} indexed chunks`, detail: health.vector_store.detail, good: health.vector_store.healthy, icon: Box },
    { title: "Embedding model", subtitle: health.embedding_model.name, detail: health.embedding_model.loaded ? "Model is loaded and ready." : "Model has not been loaded in this process.", good: health.embedding_model.loaded, icon: Brain },
    { title: "Ollama / language model", subtitle: `${health.llm.provider} · ${health.llm.model}`, detail: health.llm.detail, good: health.llm.healthy, icon: Cpu },
  ] : [];

  return (
    <>
      <PageHeader eyebrow="Diagnostics" title="System health" description="Live readiness information exposed by the FastAPI /health endpoint." action={<Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={15} className={loading ? "animate-spin" : ""} />Refresh status</Button>} />
      {error && <div className="mb-5"><StateMessage kind="error" title="Backend health unavailable" description={error} /></div>}
      {health && <div className={`mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4 ${health.status === "ok" ? "border-emerald-200 bg-emerald-50" : "border-amber-200 bg-amber-50"}`}>
        <div className="flex items-center gap-3"><div className={`flex h-9 w-9 items-center justify-center rounded-lg ${health.status === "ok" ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}><Activity size={18} /></div><div><p className="text-sm font-semibold text-ink">Application status: {health.status}</p><p className="mt-0.5 text-xs text-muted">Reported by {health.app_name} · {health.environment}</p></div></div>
        <StatusMark good={health.status === "ok"} label={health.status === "ok" ? "All exposed checks healthy" : "One or more checks degraded"} />
      </div>}
      {loading && !health ? <StateMessage kind="loading" title="Checking backend status" description="Requesting component readiness from /health." /> : health && <div className="grid gap-4 md:grid-cols-2">
        {components.map(({ title, subtitle, detail, good, icon: Icon }) => <Card className="p-5" key={title}>
          <div className="flex items-start gap-4"><div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-canvas text-slate-600"><Icon size={19} /></div><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-sm font-semibold text-ink">{title}</h2><StatusMark good={good} label={good ? "Healthy" : "Unavailable / degraded"} /></div><p className="mt-1 text-xs font-medium text-slate-600">{subtitle}</p><p className="mt-2 text-xs leading-5 text-muted">{detail}</p></div></div>
        </Card>)}
      </div>}
      <div className="mt-6 rounded-xl border border-slate-200 bg-white px-5 py-4"><p className="text-sm font-medium text-ink">Diagnostic coverage</p><p className="mt-1 text-xs leading-5 text-muted">This page only reports component checks returned by the backend. Deployment, storage capacity, and unexposed dependency status are not inferred by the frontend.</p></div>
    </>
  );
}
