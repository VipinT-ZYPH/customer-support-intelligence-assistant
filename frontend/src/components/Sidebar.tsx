import {
  Activity,
  BookOpen,
  Bot,
  Boxes,
  ChartNoAxesCombined,
  CircleHelp,
  Command,
  HeartPulse,
  Search,
} from "lucide-react";

export type PageId = "overview" | "chat" | "documents" | "retrieval" | "evaluation" | "health";

const navigation: Array<{ id: PageId; label: string; icon: typeof Activity }> = [
  { id: "overview", label: "Overview", icon: ChartNoAxesCombined },
  { id: "chat", label: "AI support chat", icon: Bot },
  { id: "documents", label: "Knowledge base", icon: BookOpen },
  { id: "retrieval", label: "Retrieval inspector", icon: Search },
  { id: "evaluation", label: "Evaluation", icon: Activity },
  { id: "health", label: "System health", icon: HeartPulse },
];

export function Sidebar({
  current,
  onNavigate,
  connected,
}: {
  current: PageId;
  onNavigate: (page: PageId) => void;
  connected: boolean | null;
}) {
  return (
    <aside className="sidebar">
      <div className="brand-lockup">
        <div className="brand-mark"><Command size={19} strokeWidth={2.2} /></div>
        <div className="brand-name">Support<span>Intelligence</span></div>
      </div>
      <div className="workspace-label">WORKSPACE</div>
      <nav className="nav-list" aria-label="Main navigation">
        {navigation.map(({ id, label, icon: Icon }) => (
          <button
            type="button"
            className={`nav-item ${current === id ? "nav-item-active" : ""}`}
            onClick={() => onNavigate(id)}
            key={id}
            aria-label={label}
            aria-current={current === id ? "page" : undefined}
          >
            <Icon size={18} strokeWidth={1.8} />
            <span>{label}</span>
          </button>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className={`connection-card ${connected ? "connection-up" : connected === false ? "connection-down" : ""}`}>
          <span className="connection-dot" />
          <div>
            <p className="text-xs font-medium text-white">Backend {connected ? "connected" : connected === false ? "unavailable" : "checking"}</p>
            <p className="mt-1 text-[11px] text-slate-400">Local API · port 8000</p>
          </div>
        </div>
        <div className="sidebar-footer">
          <Boxes size={16} />
          <span>Customer Support Intelligence</span>
        </div>
        <button className="help-link" type="button" onClick={() => onNavigate("health")}>
          <CircleHelp size={15} /> System diagnostics
        </button>
      </div>
    </aside>
  );
}
