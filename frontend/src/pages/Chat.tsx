import { useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";
import { Bot, Check, CircleAlert, CornerDownLeft, Send, Sparkles, UserRound } from "lucide-react";
import { Button, Card, errorMessage } from "../components/ui";
import { api } from "../services/api";
import type { ConflictFlag, QueryResponse } from "../types/api";

type Message = { id: string; role: "user" | "assistant"; text: string; response?: QueryResponse; error?: string };

const suggestions = [
  "My Series P400 printer is not connecting to Wi-Fi. How can I fix it?",
  "How do I replace the ink cartridge?",
  "Is my printer covered under warranty?",
  "What should I do if the printer displays an error code?",
];

function ConflictPanel({ conflict }: { conflict: ConflictFlag }) {
  return (
    <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm">
      <p className="flex items-center gap-2 font-semibold text-amber-900"><CircleAlert size={15} />Source conflict · {conflict.topic}</p>
      <p className="mt-1 text-amber-900/80">{conflict.summary}</p>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">
        <p className="rounded bg-white/70 p-2 text-xs text-amber-900"><b>{conflict.source_a}</b> ({conflict.category_a}): {conflict.excerpt_a}</p>
        <p className="rounded bg-white/70 p-2 text-xs text-amber-900"><b>{conflict.source_b}</b> ({conflict.category_b}): {conflict.excerpt_b}</p>
      </div>
      <p className="mt-2 text-xs text-amber-800">Authoritative category: {conflict.authoritative_category}</p>
    </div>
  );
}

export function Chat({ connected }: { connected: boolean | null }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, sending]);

  async function sendMessage(text: string) {
    const query = text.trim();
    if (!query || sending) return;
    setError("");
    setInput("");
    setSending(true);
    setMessages((items) => [...items, { id: crypto.randomUUID(), role: "user", text: query }]);
    try {
      const response = await api.query({ query, include_mcp_context: true });
      setMessages((items) => [...items, { id: crypto.randomUUID(), role: "assistant", text: response.answer, response }]);
    } catch (requestError) {
      const message = errorMessage(requestError);
      setError(message);
      setMessages((items) => [...items, { id: crypto.randomUUID(), role: "assistant", text: "I couldn't retrieve an answer from the support service.", error: message }]);
    } finally {
      setSending(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void sendMessage(input);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage(input);
    }
  }

  return (
    <>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div><p className="mb-1.5 text-xs font-semibold uppercase tracking-[.13em] text-brand">Customer assistant</p><h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-[28px]">AI support chat</h1><p className="mt-1.5 text-sm text-muted">Answers are generated from your indexed support knowledge.</p></div>
        <Button variant="secondary" onClick={() => { setMessages([]); setInput(""); setError(""); }} disabled={sending}>Clear conversation</Button>
      </div>
      <Card className="chat-shell flex min-h-[min(680px,calc(100vh-230px))] flex-col overflow-hidden">
        <div className="chat-topbar">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-brand"><Sparkles size={18} /></div>
          <div><p className="text-sm font-semibold text-ink">Support Intelligence</p><p className="mt-0.5 text-xs text-muted">Grounded answers · Sources included</p></div>
          <span className={`ml-auto inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ${connected === true ? "bg-emerald-50 text-emerald-700" : connected === false ? "bg-rose-50 text-rose-700" : "bg-amber-50 text-amber-700"}`}>
            <i className={`h-1.5 w-1.5 rounded-full ${connected === true ? "bg-emerald-500" : connected === false ? "bg-rose-500" : "bg-amber-500"}`} />
            {connected === true ? "Ready" : connected === false ? "Offline" : "Checking"}
          </span>
        </div>
        <div className="chat-messages">
          {messages.length === 0 ? (
            <div className="mx-auto flex w-full max-w-[680px] flex-1 flex-col justify-center py-8">
              <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand text-white shadow-sm"><Bot size={23} /></div>
              <h2 className="text-center text-xl font-semibold text-ink">How can I help your customer?</h2>
              <p className="mx-auto mt-2 max-w-md text-center text-sm leading-6 text-muted">Ask a product or policy question. The assistant will use relevant documents and cite its sources.</p>
              <div className="mt-7 grid gap-2 sm:grid-cols-2">
                {suggestions.map((question) => <button key={question} type="button" onClick={() => void sendMessage(question)} className="suggestion-card">{question}<CornerDownLeft size={14} /></button>)}
              </div>
            </div>
          ) : <div className="mx-auto w-full max-w-[760px] space-y-6 py-7">
            {messages.map((message) => <div className={`message-row ${message.role === "user" ? "message-user" : ""}`} key={message.id}>
              <div className={`message-avatar ${message.role === "assistant" ? "assistant-avatar" : "user-avatar"}`}>{message.role === "assistant" ? <Bot size={17} /> : <UserRound size={17} />}</div>
              <div className="min-w-0 flex-1">
                <p className="mb-1.5 text-xs font-semibold text-ink">{message.role === "assistant" ? "Support assistant" : "You"}</p>
                <div className={`message-bubble ${message.role === "user" ? "user-bubble" : ""}`}>
                  {message.response?.insufficient_context && <div className="mb-3 flex items-center gap-2 rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900"><CircleAlert size={15} />Insufficient support context — the response may not be answerable from indexed documents.</div>}
                  <div className="whitespace-pre-wrap text-sm leading-6 text-slate-700">{message.text}</div>
                  {message.error && <p className="mt-2 text-xs text-rose-700">Service error: {message.error}</p>}
                  {message.response && <>
                    {message.response.warnings.length > 0 && <div className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">{message.response.warnings.map((warning) => <p key={warning}>{warning}</p>)}</div>}
                    {message.response.conflicts_detected.map((conflict, index) => <ConflictPanel key={`${conflict.topic}-${index}`} conflict={conflict} />)}
                    {message.response.sources.length > 0 && <div className="mt-4 border-t border-slate-100 pt-3">
                      <p className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted"><Check size={13} className="text-emerald-600" />Sources · {message.response.sources.length}</p>
                      <div className="space-y-2">{message.response.sources.map((source) => <div className="rounded-lg border border-line bg-slate-50/70 p-3" key={source.reference_id}>
                        <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-xs font-semibold text-ink">{source.filename}</p><span className="rounded bg-white px-2 py-0.5 text-[10px] capitalize text-muted">{source.category.replaceAll("_", " ")}</span></div>
                        <p className="mt-1.5 text-xs leading-5 text-muted">{source.excerpt}</p>
                        <p className="mt-1.5 text-[10px] text-slate-400">{source.source_path} · Similarity {(source.similarity_score * 100).toFixed(1)}% · Authority {(source.authority_weight * 100).toFixed(0)}%</p>
                      </div>)}</div>
                    </div>}
                    <p className="mt-3 text-[10px] text-slate-400">{message.response.model_used} · {message.response.total_latency_ms.toFixed(0)} ms · {message.response.grounded ? "Grounded" : "Not grounded"}</p>
                  </>}
                </div>
              </div>
            </div>)}
          </div>}
          {sending && <div className="mx-auto flex w-full max-w-[760px] items-center gap-3 pb-5"><div className="message-avatar assistant-avatar"><Bot size={17} /></div><div className="flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-3 text-xs text-muted"><span className="typing-dots"><i /><i /><i /></span>Searching knowledge and preparing an answer…</div></div>}
          <div ref={endRef} />
        </div>
        <div className="chat-compose">
          {error && <p role="alert" className="mb-2 flex items-center gap-2 text-xs text-rose-700"><CircleAlert size={14} />{error}</p>}
          <form onSubmit={submit} className="compose-box">
            <label htmlFor="chat-input" className="sr-only">Ask a support question</label>
            <textarea id="chat-input" rows={2} placeholder="Ask a question about a product or policy…" value={input} onChange={(event) => setInput(event.target.value)} onKeyDown={onKeyDown} maxLength={2000} disabled={sending} />
            <button className="send-button" type="submit" disabled={sending || !input.trim()} aria-label="Send message"><Send size={17} /></button>
          </form>
          <p className="mt-2 text-center text-[10px] text-slate-400">Enter to send · Shift + Enter for a new line · Responses may require agent verification</p>
        </div>
      </Card>
    </>
  );
}
