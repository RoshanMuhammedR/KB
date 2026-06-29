"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import { api } from "@/lib/api";

export const useSagaStore = create(
  persist(
    (set, get) => ({
      token: null,
      user: null,
      documents: [],
      jobs: [],
      sourceTypes: [],
      sessions: [],
      activeSessionId: null,
      messages: [],
      loading: false,
      error: null,

      signup: async ({ name, email, password }) => {
        set({ loading: true, error: null });
        try {
          const data = await api.signup({ name, email, password });
          set({ token: data.access_token, user: data.user, loading: false });
          await get().refreshWorkspace();
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      login: async ({ email, password }) => {
        set({ loading: true, error: null });
        try {
          const data = await api.login({ email, password });
          set({ token: data.access_token, user: data.user, loading: false });
          await get().refreshWorkspace();
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      logout: () => set({
        token: null,
        user: null,
        documents: [],
        jobs: [],
        sessions: [],
        messages: [],
        activeSessionId: null,
      }),

      refreshWorkspace: async () => {
        const token = get().token;
        if (!token) return;
        const [documents, jobs, sourceTypes, sessions] = await Promise.all([
          api.documents(token),
          api.jobs(token),
          api.sourceTypes(token),
          api.chatSessions(token),
        ]);
        set({ documents, jobs, sourceTypes, sessions });
      },

      enqueueUrl: async (url, sourceType) => {
        const token = get().token;
        const job = await api.ingestUrl(token, { url, source_type: sourceType });
        set({ jobs: [job, ...get().jobs] });
        return job;
      },

      enqueueFile: async (file) => {
        const token = get().token;
        const job = await api.ingestFile(token, file);
        set({ jobs: [job, ...get().jobs] });
        return job;
      },

      refreshJobs: async () => {
        const token = get().token;
        if (!token) return;
        const jobs = await api.jobs(token);
        set({ jobs });
      },

      refreshDocuments: async () => {
        const token = get().token;
        if (!token) return;
        const documents = await api.documents(token);
        set({ documents });
      },

      deleteDocument: async (id) => {
        const token = get().token;
        await api.deleteDocument(token, id);
        set({ documents: get().documents.filter((document) => document.id !== id) });
      },

      retryJob: async (id) => {
        const token = get().token;
        const job = await api.retryJob(token, id);
        set({ jobs: get().jobs.map((item) => item.id === id ? job : item) });
      },

      cancelJob: async (id) => {
        const token = get().token;
        await api.cancelJob(token, id);
        set({ jobs: get().jobs.filter((job) => job.id !== id) });
      },

      clearCompleted: async () => {
        const token = get().token;
        await api.clearCompleted(token);
        set({ jobs: get().jobs.filter((job) => job.status !== "completed") });
      },

      loadSessions: async () => {
        const token = get().token;
        if (!token) return;
        const sessions = await api.chatSessions(token);
        set({ sessions, activeSessionId: get().activeSessionId || sessions[0]?.id || null });
      },

      selectSession: async (id) => {
        const token = get().token;
        if (!token || !id) {
          set({ activeSessionId: null, messages: [] });
          return;
        }
        const messages = await api.chatMessages(token, id);
        set({ activeSessionId: id, messages });
      },

      newChat: () => set({ activeSessionId: null, messages: [] }),

      ask: async (message) => {
        const token = get().token;
        const currentSession = get().activeSessionId;
        const optimistic = { id: `local-${Date.now()}`, role: "user", content: message, citations: [], created_at: new Date().toISOString() };
        set({ messages: [...get().messages, optimistic], loading: true });
        try {
          const response = await api.ask(token, { message, chat_session_id: currentSession, limit: 5 });
          set({
            activeSessionId: response.chat_session_id,
            messages: [
              ...get().messages,
              {
                id: `assistant-${Date.now()}`,
                role: "assistant",
                content: response.answer,
                citations: response.citations,
                created_at: new Date().toISOString(),
              },
            ],
            loading: false,
          });
          await get().loadSessions();
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      deleteChat: async (id) => {
        const token = get().token;
        await api.deleteChat(token, id);
        const sessions = get().sessions.filter((session) => session.id !== id);
        set({ sessions, activeSessionId: null, messages: [] });
      },
    }),
    {
      name: "saga.auth",
      partialize: (state) => ({ token: state.token, user: state.user }),
    }
  )
);

