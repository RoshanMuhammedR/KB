"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Check, Clock, ListTodo, Plus, RotateCcw, X } from "lucide-react";
import { toast } from "sonner";
import Topbar from "@/components/Topbar";
import TypeTag from "@/components/TypeTag";
import { formatRelative, truncate } from "@/lib/format";
import { useSagaStore } from "@/store/useSagaStore";

const TABS = ["all", "active", "completed", "failed"];

export default function JobsPage() {
  const { jobs, jobsPage, refreshJobs, loadMoreJobs, retryJob, cancelJob, clearCompleted } = useSagaStore();
  const [tab, setTab] = useState("all");

  useEffect(() => {
    refreshJobs().catch(() => {});
    const interval = setInterval(() => refreshJobs().catch(() => {}), 2500);
    return () => clearInterval(interval);
  }, [refreshJobs]);

  const counts = useMemo(() => ({
    all: jobs.length,
    active: jobs.filter((job) => job.status === "queued" || job.status === "running").length,
    completed: jobs.filter((job) => job.status === "completed").length,
    failed: jobs.filter((job) => job.status === "failed").length,
  }), [jobs]);

  const filtered = jobs.filter((job) => {
    if (tab === "all") return true;
    if (tab === "active") return job.status === "queued" || job.status === "running";
    return job.status === tab;
  });

  async function action(fn, ok) {
    try {
      await fn();
      toast.success(ok);
    } catch (error) {
      toast.error(error.message);
    }
  }

  return (
    <>
      <Topbar
        title="Jobs"
        action={counts.completed ? <button className="secondary-btn" onClick={() => action(clearCompleted, "Completed jobs cleared")}>Clear completed</button> : null}
      />
      <div className="page">
        <div className="jobs-grid">
          <Stat label="Total" value={counts.all} />
          <Stat label="Active" value={counts.active} />
          <Stat label="Completed" value={counts.completed} />
          <Stat label="Failed" value={counts.failed} />
        </div>
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          {TABS.map((item) => (
            <button key={item} className={tab === item ? "primary-btn" : "secondary-btn"} onClick={() => setTab(item)}>
              {item} <span className="mono">{counts[item]}</span>
            </button>
          ))}
        </div>
        {filtered.length === 0 ? (
          <div className="card" style={{ textAlign: "center", padding: 54 }}>
            <ListTodo size={28} />
            <h3>No jobs here</h3>
            <p className="muted">Add a source and processing jobs will appear here.</p>
            <Link className="primary-btn" href="/app/sources"><Plus size={15} /> Add source</Link>
          </div>
        ) : (
          <div className="panel">
            {filtered.map((job) => (
              <div key={job.id} style={{ padding: 14, borderBottom: "1px solid var(--border)" }}>
                <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                  <TypeTag type={job.source_type} />
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <strong>{truncate(job.source_value, 92)}</strong>
                    <div className="tiny mono">{job.step} · {formatRelative(job.completed_at || job.started_at || job.created_at)}</div>
                  </div>
                  <span className={`status ${job.status}`}>{job.status === "completed" ? <Check size={11} /> : <Clock size={11} />} {job.status}</span>
                  {job.status === "failed" ? <button className="secondary-btn" onClick={() => action(() => retryJob(job.id), "Job queued")}><RotateCcw size={14} /> Retry</button> : null}
                  {job.status === "queued" ? <button className="secondary-btn" onClick={() => action(() => cancelJob(job.id), "Job cancelled")}><X size={14} /> Cancel</button> : null}
                </div>
                <div className="progress" style={{ marginTop: 10 }}><div style={{ width: `${job.progress}%` }} /></div>
                {job.error ? <p style={{ color: "var(--danger)" }}>{job.error}</p> : null}
              </div>
            ))}
          </div>
        )}
        {jobsPage.has_more ? (
          <div style={{ display: "flex", justifyContent: "center", marginTop: 18 }}>
            <button className="secondary-btn" onClick={() => loadMoreJobs()}>
              Load more
            </button>
          </div>
        ) : null}
      </div>
    </>
  );
}

function Stat({ label, value }) {
  return <div className="card"><div className="tiny mono">{label}</div><div style={{ fontSize: 28, fontWeight: 750 }}>{value}</div></div>;
}
