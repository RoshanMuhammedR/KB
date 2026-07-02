"use client";

import { create } from "zustand";
import { persist } from "zustand/middleware";
import { api, configureAuthHandlers } from "@/lib/api";

const PAGE_SIZE = 50;
const emptyPage = { total: 0, limit: PAGE_SIZE, offset: 0, has_more: false };
const items = (page) => page?.items || [];
const meta = (page) => ({
  total: page?.total || 0,
  limit: page?.limit || PAGE_SIZE,
  offset: page?.offset || 0,
  has_more: Boolean(page?.has_more),
});

export const useSagaStore = create(
  persist(
    (set, get) => ({
      token: null,
      user: null,
      documents: [],
      documentsPage: emptyPage,
      jobs: [],
      jobsPage: emptyPage,
      sourceTypes: [],
      sessions: [],
      sessionsPage: emptyPage,
      activeSessionId: null,
      messages: [],
      messagesPage: emptyPage,
      loading: false,
      authReady: false,
      error: null,
      workspaceErrors: {},

      setSession: (data) => set({ token: data.access_token, user: data.user, authReady: true }),

      initializeAuth: async () => {
        if (get().authReady && get().token) return;
        try {
          const data = await api.refresh();
          get().setSession(data);
          await get().refreshWorkspace();
        } catch {
          get().logout(false);
          set({ authReady: true });
        }
      },

      signup: async ({ name, email, password }) => {
        set({ loading: true, error: null });
        try {
          const data = await api.signup({ name, email, password });
          get().setSession(data);
          await get().refreshWorkspace();
          set({ loading: false });
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      login: async ({ email, password }) => {
        set({ loading: true, error: null });
        try {
          const data = await api.login({ email, password });
          get().setSession(data);
          await get().refreshWorkspace();
          set({ loading: false });
        } catch (error) {
          set({ error: error.message, loading: false });
          throw error;
        }
      },

      logout: async (remote = true) => {
        if (remote) await api.logout().catch(() => {});
        set({
          token: null,
          user: null,
          documents: [],
          documentsPage: emptyPage,
          jobs: [],
          jobsPage: emptyPage,
          sessions: [],
          sessionsPage: emptyPage,
          messages: [],
          messagesPage: emptyPage,
          activeSessionId: null,
          authReady: true,
        });
      },

      refreshWorkspace: async () => {
        const token = get().token;
        if (!token) return;
        const results = await Promise.allSettled([
          api.documents(token, { limit: PAGE_SIZE, offset: 0 }),
          api.jobs(token, { limit: PAGE_SIZE, offset: 0 }),
          api.sourceTypes(token),
          api.chatSessions(token, { limit: PAGE_SIZE, offset: 0 }),
        ]);
        const errors = {};
        const next = {};
        if (results[0].status === "fulfilled") {
          next.documents = items(results[0].value);
          next.documentsPage = meta(results[0].value);
        } else errors.documents = results[0].reason.message;
        if (results[1].status === "fulfilled") {
          next.jobs = items(results[1].value);
          next.jobsPage = meta(results[1].value);
        } else errors.jobs = results[1].reason.message;
        if (results[2].status === "fulfilled") next.sourceTypes = results[2].value;
        else errors.sourceTypes = results[2].reason.message;
        if (results[3].status === "fulfilled") {
          next.sessions = items(results[3].value);
          next.sessionsPage = meta(results[3].value);
        } else errors.sessions = results[3].reason.message;
        set({ ...next, workspaceErrors: errors });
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
        const page = await api.jobs(token, { limit: PAGE_SIZE, offset: 0 });
        set({ jobs: items(page), jobsPage: meta(page) });
      },

      loadMoreJobs: async () => {
        const token = get().token;
        const { jobsPage } = get();
        if (!token || !jobsPage.has_more) return;
        const page = await api.jobs(token, {
          limit: PAGE_SIZE,
          offset: jobsPage.offset + jobsPage.limit,
        });
        set({ jobs: [...get().jobs, ...items(page)], jobsPage: meta(page) });
      },

      refreshDocuments: async () => {
        const token = get().token;
        if (!token) return;
        const page = await api.documents(token, { limit: PAGE_SIZE, offset: 0 });
        set({ documents: items(page), documentsPage: meta(page) });
      },

      loadMoreDocuments: async () => {
        const token = get().token;
        const { documentsPage } = get();
        if (!token || !documentsPage.has_more) return;
        const page = await api.documents(token, {
          limit: PAGE_SIZE,
          offset: documentsPage.offset + documentsPage.limit,
        });
        set({ documents: [...get().documents, ...items(page)], documentsPage: meta(page) });
      },

      deleteDocument: async (id) => {
        const token = get().token;
        await api.deleteDocument(token, id);
        set({ documents: get().documents.filter((document) => document.id !== id) });
      },

      retryJob: async (id) => {
        const token = get().token;
        const job = await api.retryJob(token, id);
        set({ jobs: get().jobs.map((item) => (item.id === id ? job : item)) });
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
        const page = await api.chatSessions(token, { limit: PAGE_SIZE, offset: 0 });
        const sessions = items(page);
        set({ sessions, sessionsPage: meta(page), activeSessionId: get().activeSessionId || sessions[0]?.id || null });
      },

      loadMoreSessions: async () => {
        const token = get().token;
        const { sessionsPage } = get();
        if (!token || !sessionsPage.has_more) return;
        const page = await api.chatSessions(token, {
          limit: PAGE_SIZE,
          offset: sessionsPage.offset + sessionsPage.limit,
        });
        set({ sessions: [...get().sessions, ...items(page)], sessionsPage: meta(page) });
      },

      selectSession: async (id) => {
        const token = get().token;
        if (!token || !id) {
          set({ activeSessionId: null, messages: [], messagesPage: emptyPage });
          return;
        }
        const page = await api.chatMessages(token, id, { limit: PAGE_SIZE, offset: 0 });
        set({ activeSessionId: id, messages: items(page), messagesPage: meta(page) });
      },

      loadMoreMessages: async () => {
        const token = get().token;
        const { activeSessionId, messagesPage } = get();
        if (!token || !activeSessionId || !messagesPage.has_more) return;
        const page = await api.chatMessages(token, activeSessionId, {
          limit: PAGE_SIZE,
          offset: messagesPage.offset + messagesPage.limit,
        });
        set({ messages: [...get().messages, ...items(page)], messagesPage: meta(page) });
      },

      newChat: () => set({ activeSessionId: null, messages: [], messagesPage: emptyPage }),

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
        set({ sessions, activeSessionId: null, messages: [], messagesPage: emptyPage });
      },
    }),
    {
      name: "saga.auth",
      partialize: (state) => ({ user: state.user }),
    }
  )
);

configureAuthHandlers({
  getToken: () => useSagaStore.getState().token,
  setSession: (data) => useSagaStore.getState().setSession(data),
  clearSession: () => useSagaStore.getState().logout(false),
});
