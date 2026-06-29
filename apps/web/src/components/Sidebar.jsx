"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BookOpen, ListTodo, MessageSquare, Plus, Trash2 } from "lucide-react";
import { useSagaStore } from "@/store/useSagaStore";

export default function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout, jobs, sessions, activeSessionId, selectSession, newChat, deleteChat } = useSagaStore();
  const activeJobs = jobs.filter((job) => job.status === "queued" || job.status === "running").length;

  const nav = [
    { href: "/app/library", label: "Library", icon: BookOpen },
    { href: "/app/chat", label: "Ask", icon: MessageSquare },
    { href: "/app/jobs", label: "Jobs", icon: ListTodo, badge: activeJobs },
  ];

  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="mark">S</div>
        <div>
          <div className="brand-title">Saga</div>
          <div className="tiny mono">knowledge base</div>
        </div>
      </div>

      <div style={{ padding: "0 12px 14px" }}>
        <button className="primary-btn" style={{ width: "100%" }} onClick={() => router.push("/app/sources")}>
          <Plus size={16} /> Add source
        </button>
      </div>

      <nav className="nav">
        {nav.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link key={item.href} className={`nav-link ${active ? "active" : ""}`} href={item.href}>
              <Icon size={16} />
              <span style={{ flex: 1 }}>{item.label}</span>
              {item.badge ? <span className="status running">{item.badge}</span> : null}
            </Link>
          );
        })}
      </nav>

      <div style={{ padding: "22px 16px 8px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span className="tiny mono" style={{ textTransform: "uppercase", letterSpacing: ".08em" }}>Chats</span>
        <button className="ghost-btn" onClick={() => { newChat(); router.push("/app/chat"); }} title="New chat">
          <Plus size={14} />
        </button>
      </div>
      <div style={{ flex: 1, overflow: "auto", padding: "0 8px 12px" }}>
        {sessions.length === 0 ? (
          <p className="tiny" style={{ padding: "0 8px" }}>No conversations yet.</p>
        ) : sessions.map((session) => (
          <button
            key={session.id}
            className={`chat-link ${activeSessionId === session.id ? "active" : ""}`}
            onClick={() => { selectSession(session.id); router.push("/app/chat"); }}
          >
            <span style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{session.title}</span>
            <Trash2
              size={13}
              onClick={(event) => {
                event.stopPropagation();
                deleteChat(session.id);
              }}
            />
          </button>
        ))}
      </div>

      <div style={{ borderTop: "1px solid var(--border)", padding: 12, display: "flex", gap: 10, alignItems: "center" }}>
        <div className="mark" style={{ width: 28, height: 28, fontSize: 13 }}>{(user?.name || user?.email || "?").slice(0, 1).toUpperCase()}</div>
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ fontSize: 13, fontWeight: 700, overflow: "hidden", textOverflow: "ellipsis" }}>{user?.name || "Reader"}</div>
          <div className="tiny mono" style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{user?.email}</div>
        </div>
        <button className="ghost-btn" onClick={logout}>Sign out</button>
      </div>
    </aside>
  );
}

