"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { toast } from "sonner";
import { useSagaStore } from "@/store/useSagaStore";

export default function AuthPage() {
  const router = useRouter();
  const { signup, login, loading } = useSagaStore();
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });

  async function submit(event) {
    event.preventDefault();
    try {
      if (mode === "signup") {
        await signup(form);
        toast.success("Welcome to Saga.");
      } else {
        await login({ email: form.email, password: form.password });
        toast.success("Welcome back.");
      }
      router.push("/app/library");
    } catch (error) {
      toast.error(error.message);
    }
  }

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <div className="brand" style={{ padding: 0 }}>
          <div className="mark">S</div>
          <div>
            <div className="brand-title">Saga</div>
            <div className="tiny mono">universal knowledge base</div>
          </div>
        </div>
        <h1>{mode === "signup" ? "Create your workspace" : "Sign in to your workspace"}</h1>
        <p className="muted">{mode === "signup" ? "Start ingesting sources in seconds." : "Pick up where you left off."}</p>
        <form className="stack" style={{ marginTop: 28 }} onSubmit={submit}>
          {mode === "signup" ? (
            <label className="stack">
              <span className="tiny mono">Name</span>
              <input className="field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Jane Reader" />
            </label>
          ) : null}
          <label className="stack">
            <span className="tiny mono">Email</span>
            <input className="field" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="reader@saga.local" />
          </label>
          <label className="stack">
            <span className="tiny mono">Password</span>
            <input className="field" type="password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="password123" />
          </label>
          <button className="primary-btn" type="submit" disabled={loading} style={{ width: "100%", padding: "11px 12px" }}>
            {loading ? "Working..." : mode === "signup" ? "Create account" : "Sign in"}
            <ArrowRight size={15} />
          </button>
        </form>
        <p style={{ textAlign: "center", marginTop: 24 }} className="muted">
          {mode === "signup" ? "Already have an account?" : "New to Saga?"}{" "}
          <button className="ghost-btn" onClick={() => setMode(mode === "signup" ? "login" : "signup")}>
            {mode === "signup" ? "Sign in" : "Create an account"}
          </button>
        </p>
      </div>
    </div>
  );
}

