"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Sidebar from "@/components/Sidebar";
import { useSagaStore } from "@/store/useSagaStore";

export default function Workspace({ children }) {
  const router = useRouter();
  const { token, refreshWorkspace } = useSagaStore();

  useEffect(() => {
    if (!token) {
      router.replace("/auth");
      return;
    }
    refreshWorkspace().catch(() => {});
  }, [token, router, refreshWorkspace]);

  if (!token) return null;
  return (
    <div className="shell">
      <Sidebar />
      <main className="main">{children}</main>
    </div>
  );
}

