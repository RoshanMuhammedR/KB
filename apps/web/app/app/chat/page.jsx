"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowUp, BookOpen, FileText, Plus, Sparkles, X } from "lucide-react";
import { toast } from "sonner";
import Topbar from "@/components/Topbar";
import TypeTag from "@/components/TypeTag";
import { truncate } from "@/lib/format";
import { useSagaStore } from "@/store/useSagaStore";

const SUGGESTED = [
  "Summarise my newest source.",
  "What are the most important ideas in my library?",
  "Give me an actionable outline from the retrieved context.",
  "What should I revisit next?",
];

export default function ChatPage() {
  const {
    documents,
    sessions,
    sessionsPage,
    messages,
    messagesPage,
    activeSessionId,
    loading,
    loadSessions,
    loadMoreSessions,
    selectSession,
    loadMoreMessages,
    newChat,
    ask,
    refreshDocuments,
  } = useSagaStore();
  const [input, setInput] = useState("");
  const [selectedCitation, setSelectedCitation] = useState(null);
  const activeSession = useMemo(() => sessions.find((session) => session.id === activeSessionId), [sessions, activeSessionId]);
  const readyDocs = documents.filter((doc) => doc.status === "done");

  useEffect(() => {
    loadSessions().catch(() => {});
    refreshDocuments().catch(() => {});
  }, [loadSessions, refreshDocuments]);

  async function send(text) {
    const value = text.trim();
    if (!value || loading) return;
    setInput("");
    try {
      await ask(value);
    } catch (error) {
      toast.error(error.message);
    }
  }

  return (
    <div className="chat-page">
      <Topbar
        title={activeSession?.title || "New conversation"}
        action={<button className="secondary-btn" onClick={newChat}><Plus size={15} /> New</button>}
      />
      <div className="chat-layout">
        <aside className="chat-list">
          <div className="tiny mono" style={{ marginBottom: 10 }}>Conversations</div>
          {sessions.length === 0 ? <p className="tiny">No chats yet.</p> : sessions.map((session) => (
            <button key={session.id} className="chat-link" onClick={() => selectSession(session.id)}>
              {truncate(session.title, 34)}
            </button>
          ))}
          {sessionsPage.has_more ? (
            <button className="ghost-btn" onClick={() => loadMoreSessions()}>Load more</button>
          ) : null}
        </aside>
        <section className="chat-thread">
          <div className="message-scroll">
            <div className="messages">
              {messagesPage.has_more ? (
                <button className="ghost-btn" onClick={() => loadMoreMessages()}>Load earlier</button>
              ) : null}
              {messages.length === 0 ? (
                <EmptyChat readyCount={readyDocs.length} onAsk={send} />
              ) : messages.map((message) => (
                <Message
                  key={message.id}
                  message={message}
                  onSelectCitation={setSelectedCitation}
                />
              ))}
              {loading ? <div className="muted mono"><Sparkles size={14} /> retrieving · synthesising</div> : null}
            </div>
          </div>
          <div className="composer">
            <form onSubmit={(event) => { event.preventDefault(); send(input); }}>
              <textarea
                className="field"
                rows={1}
                value={input}
                placeholder={readyDocs.length ? "Ask anything across your library..." : "Add a source first, then ask away..."}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    send(input);
                  }
                }}
              />
              <button className="primary-btn" disabled={!input.trim() || loading}><ArrowUp size={16} /></button>
            </form>
            <div className="tiny mono" style={{ maxWidth: 820, margin: "8px auto 0" }}>
              Grounded in {readyDocs.length} {readyDocs.length === 1 ? "source" : "sources"}
            </div>
          </div>
        </section>
      </div>
      {selectedCitation ? (
        <CitationDrawer citation={selectedCitation} onClose={() => setSelectedCitation(null)} />
      ) : null}
    </div>
  );
}

function EmptyChat({ readyCount, onAsk }) {
  return (
    <div className="card" style={{ padding: 36 }}>
      <BookOpen size={24} />
      <h2>Ask your library</h2>
      <p className="muted">
        {readyCount ? `Saga retrieves relevant chunks from your ${readyCount} sources and answers with citations.` : "You have not ingested anything yet."}
      </p>
      {readyCount ? (
        <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))" }}>
          {SUGGESTED.map((question) => (
            <button className="card" key={question} onClick={() => onAsk(question)} style={{ textAlign: "left" }}>{question}</button>
          ))}
        </div>
      ) : <Link className="primary-btn" href="/app/sources"><Plus size={15} /> Add a source</Link>}
    </div>
  );
}

function Message({ message, onSelectCitation }) {
  if (message.role === "user") {
    return <div className="message user">{message.content}</div>;
  }
  return (
    <div className="message assistant">
      <div className="tiny mono" style={{ marginBottom: 8 }}>Saga</div>
      <p>{message.content}</p>
      {message.citations?.length ? (
        <div className="citation-badges" aria-label="Citations">
          {message.citations.map((citation, index) => (
            <button
              className="citation-badge"
              key={`${citation.chunk_id}-${index}`}
              onClick={() => onSelectCitation({ ...citation, citationIndex: index + 1 })}
              title={citation.document_title || citation.document_id}
            >
              <FileText size={13} />
              <span>{citationLabel(citation)}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function CitationDrawer({ citation, onClose }) {
  return (
    <aside className="citation-drawer" aria-label="Citation details">
      <div className="citation-drawer-header">
        <div>
          <div className="tiny mono">Citation {citation.citationIndex}</div>
          <h3>{citationLabel(citation, 46)}</h3>
        </div>
        <button className="ghost-btn icon-btn" onClick={onClose} aria-label="Close citation">
          <X size={16} />
        </button>
      </div>
      <div className="citation-drawer-meta">
        <TypeTag type={citation.source_type} />
        {citation.score ? <span className="tiny mono">{Math.round(citation.score * 100)}% match</span> : null}
      </div>
      {citation.locator ? <div className="tiny mono">{citation.locator}</div> : null}
      <div className="citation-text">{citation.snippet || "No snippet available for this citation."}</div>
      <div className="citation-source">
        <div className="tiny mono">Source</div>
        <div>{citation.document_title || citation.document_id}</div>
      </div>
    </aside>
  );
}

function citationLabel(citation, max = 24) {
  const raw = citation.document_title || citation.metadata?.filename || citation.document_id || "source";
  const filename = String(raw).split("/").filter(Boolean).pop() || raw;
  return truncate(filename, max);
}
