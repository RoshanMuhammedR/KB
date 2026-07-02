"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { LayoutGrid, Plus, Rows3, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import Topbar from "@/components/Topbar";
import TypeTag from "@/components/TypeTag";
import { formatNumber, formatRelative, truncate } from "@/lib/format";
import { useSagaStore } from "@/store/useSagaStore";

export default function LibraryPage() {
  const { documents, documentsPage, refreshDocuments, loadMoreDocuments, deleteDocument } = useSagaStore();
  const [query, setQuery] = useState("");
  const [view, setView] = useState("table");

  useEffect(() => { refreshDocuments().catch(() => {}); }, [refreshDocuments]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return documents;
    return documents.filter((doc) =>
      `${doc.title} ${doc.source_type} ${doc.source_value}`.toLowerCase().includes(q)
    );
  }, [documents, query]);

  async function remove(id) {
    try {
      await deleteDocument(id);
      toast.success("Document deleted");
    } catch (error) {
      toast.error(error.message);
    }
  }

  return (
    <>
      <Topbar
        title="Library"
        action={<Link className="primary-btn" href="/app/sources"><Plus size={15} /> New source</Link>}
      />
      <div className="page">
        <div style={{ display: "flex", gap: 12, alignItems: "center", marginBottom: 18 }}>
          <div className="field" style={{ display: "flex", gap: 8, alignItems: "center", maxWidth: 430 }}>
            <Search size={15} className="muted" />
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search documents..." style={{ border: 0, outline: 0, background: "transparent", flex: 1 }} />
            <span className="tiny mono">{documents.length}</span>
          </div>
          <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
            <button className="secondary-btn" onClick={() => setView("table")}><Rows3 size={15} /></button>
            <button className="secondary-btn" onClick={() => setView("grid")}><LayoutGrid size={15} /></button>
          </div>
        </div>

        {filtered.length === 0 ? (
          <div className="card" style={{ textAlign: "center", padding: 54 }}>
            <h3>No documents yet</h3>
            <p className="muted">Add a YouTube video, GitHub repo, PDF, or text file to start building your library.</p>
            <Link className="primary-btn" href="/app/sources" style={{ marginTop: 14 }}>Add source</Link>
          </div>
        ) : view === "grid" ? (
          <div className="grid source-grid">
            {filtered.map((doc) => (
              <div className="card" key={doc.id}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                  <TypeTag type={doc.source_type} />
                  <span className={`status ${doc.status}`}>{doc.status}</span>
                </div>
                <h3>{truncate(doc.title, 80)}</h3>
                <p className="tiny">{truncate(doc.source_value, 90)}</p>
                <p className="tiny mono">{formatNumber(doc.raw_text_length)} chars · {formatNumber(doc.chunk_count)} chunks</p>
                <button className="danger-btn" onClick={() => remove(doc.id)}><Trash2 size={14} /> Delete</button>
              </div>
            ))}
          </div>
        ) : (
          <div className="panel">
            <div className="row header">
              <div>Title</div><div>Type</div><div>Chunks</div><div>Added</div><div>Status</div><div />
            </div>
            {filtered.map((doc) => (
              <div className="row" key={doc.id}>
                <div>
                  <strong>{truncate(doc.title, 86)}</strong>
                  <div className="tiny">{truncate(doc.source_value, 94)}</div>
                </div>
                <TypeTag type={doc.source_type} />
                <div className="mono tiny">{formatNumber(doc.chunk_count)}</div>
                <div className="mono tiny">{formatRelative(doc.created_at)}</div>
                <span className={`status ${doc.status}`}>{doc.status}</span>
                <button className="ghost-btn" onClick={() => remove(doc.id)}><Trash2 size={14} /></button>
              </div>
            ))}
          </div>
        )}
        {documentsPage.has_more ? (
          <div style={{ display: "flex", justifyContent: "center", marginTop: 18 }}>
            <button className="secondary-btn" onClick={() => loadMoreDocuments()}>
              Load more
            </button>
          </div>
        ) : null}
      </div>
    </>
  );
}
