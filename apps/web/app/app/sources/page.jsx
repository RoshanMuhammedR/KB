"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Link2, Upload } from "lucide-react";
import { toast } from "sonner";
import Topbar from "@/components/Topbar";
import TypeTag from "@/components/TypeTag";
import { detectUrlSource } from "@/lib/sources";
import { truncate } from "@/lib/format";
import { useSagaStore } from "@/store/useSagaStore";

export default function SourcesPage() {
  const { sourceTypes, jobs, refreshWorkspace, enqueueUrl, enqueueFile } = useSagaStore();
  const [url, setUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const fileRef = useRef(null);
  const detected = useMemo(() => detectUrlSource(url), [url]);

  useEffect(() => { refreshWorkspace().catch(() => {}); }, [refreshWorkspace]);

  async function submitUrl(event) {
    event.preventDefault();
    if (!detected || !["youtube", "github"].includes(detected)) {
      toast.error("Only YouTube and GitHub URLs are active right now.");
      return;
    }
    setSubmitting(true);
    try {
      await enqueueUrl(url, detected);
      setUrl("");
      toast.success("Source queued", { description: "Track progress in Jobs." });
    } catch (error) {
      toast.error(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function submitFile(file) {
    if (!file) return;
    setSubmitting(true);
    try {
      await enqueueFile(file);
      toast.success("File queued", { description: "Track progress in Jobs." });
    } catch (error) {
      toast.error(error.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <Topbar title="Add source" action={<Link className="secondary-btn" href="/app/jobs">Jobs</Link>} />
      <div className="page" style={{ maxWidth: 900 }}>
        <h2>Add a new source</h2>
        <p className="muted">Ingest YouTube transcripts, public GitHub docs, PDFs, and text files.</p>

        <form onSubmit={submitUrl} className="panel" style={{ marginTop: 22, padding: 12 }}>
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            <Link2 size={17} className="muted" />
            <input className="field" style={{ border: 0 }} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Paste a YouTube or GitHub repository URL..." />
            {detected ? <TypeTag type={detected} /> : null}
            <button className="primary-btn" disabled={!url.trim() || submitting}><ArrowRight size={15} /> Queue</button>
          </div>
          {detected && !["youtube", "github"].includes(detected) ? <p className="tiny">This URL type is coming soon.</p> : null}
        </form>

        <div style={{ marginTop: 28 }}>
          <h3>Upload a file</h3>
          <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))" }}>
            <button className="card" onClick={() => fileRef.current?.click()} disabled={submitting} style={{ textAlign: "left" }}>
              <TypeTag type="pdf" />
              <p className="tiny">PDF documents</p>
              <Upload size={16} />
            </button>
            <button className="card" onClick={() => fileRef.current?.click()} disabled={submitting} style={{ textAlign: "left" }}>
              <TypeTag type="local_file" />
              <p className="tiny">.txt, .md, .markdown</p>
              <Upload size={16} />
            </button>
          </div>
          <input ref={fileRef} hidden type="file" accept=".pdf,.txt,.md,.markdown" onChange={(event) => submitFile(event.target.files?.[0])} />
        </div>

        <div style={{ marginTop: 30 }}>
          <h3>Source catalog</h3>
          <div className="grid source-grid">
            {sourceTypes.map((source) => (
              <div key={source.id} className={`card ${source.active ? "" : "disabled"}`}>
                <TypeTag type={source.id} />
                <p className="tiny">{source.description}</p>
                <span className={`status ${source.active ? "completed" : "queued"}`}>{source.active ? "active" : "coming soon"}</span>
              </div>
            ))}
          </div>
        </div>

        {jobs.length ? (
          <div style={{ marginTop: 30 }}>
            <h3>Recent jobs</h3>
            <div className="panel">
              {jobs.slice(0, 5).map((job) => (
                <div className="row" key={job.id}>
                  <div><strong>{truncate(job.source_value, 80)}</strong><div className="tiny">{job.step}</div></div>
                  <TypeTag type={job.source_type} />
                  <div className="mono tiny">{job.progress}%</div>
                  <span className={`status ${job.status}`}>{job.status}</span>
                  <div className="progress"><div style={{ width: `${job.progress}%` }} /></div>
                  <Link className="ghost-btn" href="/app/jobs">View</Link>
                </div>
              ))}
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}

