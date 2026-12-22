import { Suspense, lazy, useEffect, useState } from "react";
import { Bell, ChevronDown } from "lucide-react";
import { Sidebar, type PageId } from "./components/Sidebar";
import { api } from "./services/api";

const Overview = lazy(() => import("./pages/Overview").then((module) => ({ default: module.Overview })));
const Chat = lazy(() => import("./pages/Chat").then((module) => ({ default: module.Chat })));
const Documents = lazy(() => import("./pages/Documents").then((module) => ({ default: module.Documents })));
const Retrieval = lazy(() => import("./pages/Retrieval").then((module) => ({ default: module.Retrieval })));
const Evaluation = lazy(() => import("./pages/Evaluation").then((module) => ({ default: module.Evaluation })));
const Health = lazy(() => import("./pages/Health").then((module) => ({ default: module.Health })));

const pageTitles: Record<PageId, string> = {
  overview: "Overview",
  chat: "AI support chat",
  documents: "Knowledge base",
  retrieval: "Retrieval inspector",
  evaluation: "Evaluation",
  health: "System health",
};

function App() {
  const [page, setPage] = useState<PageId>("overview");
  const [chatVisited, setChatVisited] = useState(false);
  const [connected, setConnected] = useState<boolean | null>(null);

  function navigate(nextPage: PageId) {
    if (nextPage === "chat") setChatVisited(true);
    setPage(nextPage);
  }

  useEffect(() => {
    let active = true;
    const check = () => api.getHealth().then(
      () => { if (active) setConnected(true); },
      () => { if (active) setConnected(false); },
    );
    void check();
    const interval = window.setInterval(() => void check(), 30_000);
    return () => { active = false; window.clearInterval(interval); };
  }, []);

  return (
    <div className="app-shell">
      <Sidebar current={page} onNavigate={navigate} connected={connected} />
      <main className="main-panel">
        <header className="topbar">
          <div className="flex items-center gap-2 text-xs text-muted"><span>Workspace</span><span className="text-slate-300">/</span><span className="font-medium text-slate-600">{pageTitles[page]}</span></div>
          <div className="flex items-center gap-3">
            <span className="hidden text-xs text-muted sm:inline">Customer support workspace</span>
            <button type="button" aria-label="Notifications (no notifications)" title="No notifications" className="topbar-icon"><Bell size={17} /></button>
            <div className="topbar-profile"><span className="profile-avatar">CS</span><span className="hidden text-xs font-medium text-slate-700 sm:inline">Support team</span><ChevronDown size={13} className="text-slate-400" /></div>
          </div>
        </header>
        <div className="page-content">
          <Suspense fallback={<div className="py-12"><p className="text-sm text-muted">Loading workspace…</p></div>}>
            {page === "overview" && <Overview onNavigate={navigate} />}
            {chatVisited && <div className={page === "chat" ? "" : "hidden"}><Chat connected={connected} /></div>}
            {page === "documents" && <Documents />}
            {page === "retrieval" && <Retrieval />}
            {page === "evaluation" && <Evaluation />}
            {page === "health" && <Health />}
          </Suspense>
        </div>
        <footer className="page-footer"><span>Customer Support Intelligence Assistant</span><span>Grounded in your support knowledge</span></footer>
      </main>
    </div>
  );
}

export default App;
