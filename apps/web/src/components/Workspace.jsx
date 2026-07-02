"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Sidebar from "@/components/Sidebar";
import { useSagaStore } from "@/store/useSagaStore";

export default function Workspace({ children }) {
  const router = useRouter();
  const { token, authReady, initializeAuth, refreshWorkspace } = useSagaStore();

  useEffect(() => {
    initializeAuth().catch(() => {});
  }, [initializeAuth]);

  useEffect(() => {
    if (!authReady) return;
    if (!token) {
      router.replace("/auth");
      return;
    }
    refreshWorkspace().catch(() => {});
  }, [authReady, token, router, refreshWorkspace]);

  if (!authReady || !token) return null;
  return (
    <div className="shell">
      <Sidebar />
      <main className="main">{children}</main>
    </div>
  );
}
