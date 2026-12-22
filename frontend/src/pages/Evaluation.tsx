import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, Clock3, Play, RefreshCw, Target } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Card, errorMessage, formatDate, MetricCard, PageHeader, percent, StateMessage } from "../components/ui";
import { api } from "../services/api";
import type { EvaluationSummary } from "../types/api";

export function Evaluation() {
  const [report, setReport] = useState<EvaluationSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [runGeneration, setRunGeneration] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setReport(await api.getEvaluation()); }
    catch (requestError) {
      if (requestError instanceof Error && "status" in requestError && requestError.status === 404) setReport(null);
      else setError(errorMessage(requestError));
    } finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function run() {
    setRunning(true);
    setError("");
    setNotice("");
    try {
      const result = await api.runEvaluation({ k: 5, run_generation: runGeneration });
      setReport(result);
      setNotice("New evaluation completed. Metrics below are from this run.");
    } catch (requestError) { setError(errorMessage(requestError)); }
    finally { setRunning(false); }
  }

  const itemData = report?.items.slice(0, 14).map((item, index) => ({
    question: `Q${index + 1}`,
    precision: item.precision_at_k,
    recall: item.recall_at_k,
    mrr: item.mrr,
  })) ?? [];
  const typeData = report ? Object.entries(report.breakdown_by_type).map(([type, metrics]) => ({
    type: type.replaceAll("_", " "),
    precision: metrics.precision_at_k ?? 0,
    recall: metrics.recall_at_k ?? 0,
    hitRate: metrics.hit_rate ?? 0,
  })) : [];

  return (
    <>
      <PageHeader eyebrow="Quality & performance" title="Evaluation" description="Measured retrieval quality from the backend's ground-truth evaluation dataset." action={<Button onClick={() => void run()} disabled={running || loading}><Play size={15} />{running ? "Evaluation running…" : "Run evaluation"}</Button>} />
      <Card className="mb-5 flex flex-wrap items-center justify-between gap-4 p-4">
        <div><p className="text-sm font-medium text-ink">Evaluation settings</p><p className="mt-1 text-xs text-muted">Uses the backend dataset and persists the resulting report.</p></div>
        <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-700"><input type="checkbox" checked={runGeneration} onChange={(event) => setRunGeneration(event.target.checked)} disabled={running} className="h-4 w-4 accent-brand" />Include LLM generation metrics <span className="text-xs text-muted">(slower)</span></label>
      </Card>
      {notice && <p className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800" role="status">{notice}</p>}
      {error && <div className="mb-5"><StateMessage kind="error" title="Evaluation data unavailable" description={error} /></div>}
      {report ? <>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-blue-100 bg-blue-50/60 px-4 py-3">
          <p className="text-sm font-medium text-blue-950">{notice || "Latest persisted evaluation report"}</p>
          <p className="text-xs text-blue-800">{report.total_questions} questions · k={report.k} · {report.run_generation ? "Generation enabled" : "Retrieval only"} · {formatDate(report.timestamp)}</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard label={`Precision@${report.k}`} value={percent(report.avg_precision_at_k)} detail="Average relevant results in top-k" icon={<Target size={19} />} />
          <MetricCard label={`Recall@${report.k}`} value={percent(report.avg_recall_at_k)} detail="Average expected evidence retrieved" icon={<Activity size={19} />} tone="green" />
          <MetricCard label="Hit rate" value={percent(report.hit_rate)} detail="Questions with a relevant result" icon={<Target size={19} />} tone="slate" />
          <MetricCard label="Mean reciprocal rank" value={report.mrr.toFixed(3)} detail={`Avg latency ${report.avg_latency_ms.toFixed(0)} ms`} icon={<Clock3 size={19} />} tone="amber" />
        </div>
        <div className="mt-5 grid gap-5 xl:grid-cols-2">
          <Card className="overflow-hidden"><div className="section-heading"><div><h2 className="section-title">Per-question retrieval metrics</h2><p className="section-subtitle">Precision, recall, and MRR · first {itemData.length} dataset items</p></div></div>
            {itemData.length ? <div className="h-[280px] px-4 pb-4"><ResponsiveContainer width="100%" height="100%"><BarChart data={itemData} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}><CartesianGrid stroke="#eef1f5" vertical={false} /><XAxis dataKey="question" tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#8290a4" }} /><YAxis domain={[0, 1]} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#8290a4" }} /><Tooltip formatter={(value) => Number(value).toFixed(3)} /><Bar dataKey="precision" fill="#3569d4" radius={[3, 3, 0, 0]} /><Bar dataKey="recall" fill="#7fa2e9" radius={[3, 3, 0, 0]} /><Bar dataKey="mrr" fill="#a9bee9" radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></div> : <div className="p-5"><StateMessage title="Per-question metrics unavailable" description="This report does not include result items." /></div>}
          </Card>
          <Card className="overflow-hidden"><div className="section-heading"><div><h2 className="section-title">Performance by question type</h2><p className="section-subtitle">Backend-provided metric breakdown</p></div></div>
            {typeData.length ? <div className="h-[280px] px-4 pb-4"><ResponsiveContainer width="100%" height="100%"><BarChart data={typeData} margin={{ top: 10, right: 8, left: -20, bottom: 5 }}><CartesianGrid stroke="#eef1f5" vertical={false} /><XAxis dataKey="type" tickLine={false} axisLine={false} tick={{ fontSize: 10, fill: "#8290a4" }} interval={0} /><YAxis domain={[0, 1]} tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: "#8290a4" }} /><Tooltip formatter={(value) => Number(value).toFixed(3)} /><Bar dataKey="precision" name="Precision" fill="#3569d4" radius={[3, 3, 0, 0]} /><Bar dataKey="recall" name="Recall" fill="#7fa2e9" radius={[3, 3, 0, 0]} /><Bar dataKey="hitRate" name="Hit rate" fill="#a9bee9" radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></div> : <div className="p-5"><StateMessage title="Question-type breakdown unavailable" description="No breakdown is included in this report." /></div>}
          </Card>
        </div>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard label="Conflict F1" value={percent(report.conflict_f1)} detail={`Precision ${percent(report.conflict_precision)} · Recall ${percent(report.conflict_recall)}`} icon={<AlertTriangle size={19} />} tone="amber" />
          <MetricCard label="Context relevance" value={percent(report.avg_context_relevance)} detail="Average context relevance" icon={<Activity size={19} />} />
          <MetricCard label="Faithfulness" value={percent(report.avg_faithfulness)} detail={report.run_generation ? "LLM generation metric" : "Not measured in retrieval-only run"} icon={<Target size={19} />} tone="green" />
          <MetricCard label="Error rate" value={percent(report.error_rate)} detail={`${report.false_positive_conflicts} false-positive conflicts`} icon={<AlertTriangle size={19} />} tone="slate" />
        </div>
      </> : loading || running ? <div className="mt-5"><StateMessage kind="loading" title={running ? "Evaluation is running" : "Loading evaluation report"} description={running ? "The backend is processing the configured dataset; this may take a few minutes." : "Checking for a previously saved evaluation."} /></div> : <Card className="mt-5 p-5"><StateMessage title="No evaluation report yet" description="Run an evaluation to generate measured metrics from the backend dataset." /><Button className="mt-4" onClick={() => void run()} disabled={running}><Play size={15} />Run evaluation</Button></Card>}
      {report && <div className="mt-5 flex justify-end"><Button variant="secondary" onClick={() => void load()} disabled={loading}><RefreshCw size={14} className={loading ? "animate-spin" : ""} />Refresh report</Button></div>}
    </>
  );
}
