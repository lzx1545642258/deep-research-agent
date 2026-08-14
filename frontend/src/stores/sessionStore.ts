import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ChatMessage, FileEntry, MonitorEvent } from "../api/types";
import { truncate, uid } from "../utils/format";

export type SessionStatus = "idle" | "running" | "done" | "cancelled" | "error";

export interface SessionMeta {
  threadId: string;
  title: string;
  createdAt: number;
  lastActiveAt: number;
  status: SessionStatus;
  sessionDir?: string; // 来自 session_created 事件，持久化用于产物定位
  messages: ChatMessage[];
}

interface SessionState {
  sessions: SessionMeta[];
  activeThreadId: string | null;
  createSession: (query?: string) => SessionMeta;
  getSession: (threadId: string) => SessionMeta | undefined;
  setActive: (threadId: string) => void;
  updateSession: (threadId: string, patch: Partial<SessionMeta>) => void;
  addMessage: (threadId: string, msg: ChatMessage) => void;
  updateMessage: (threadId: string, msgId: string, patch: Partial<ChatMessage>) => void;
  /** 追加过程事件到当前会话的最后一条助手消息（对应正在执行的任务） */
  appendEvent: (threadId: string, ev: MonitorEvent) => void;
  /** 更新最后一条助手消息的产物文件快照 */
  updateLastAssistantFiles: (threadId: string, files: FileEntry[]) => void;
  deleteSession: (threadId: string) => void;
}

export const useSessionStore = create<SessionState>()(
  persist(
    (set, get) => ({
      sessions: [],
      activeThreadId: null,

      createSession: (query) => {
        const threadId = uid();
        const meta: SessionMeta = {
          threadId,
          title: query ? truncate(query, 30) : "未命名会话",
          createdAt: Date.now(),
          lastActiveAt: Date.now(),
          status: "idle",
          messages: [],
        };
        set((s) => ({
          sessions: [meta, ...s.sessions],
          activeThreadId: threadId,
        }));
        return meta;
      },

      getSession: (threadId) =>
        get().sessions.find((s) => s.threadId === threadId),

      setActive: (threadId) => set({ activeThreadId: threadId }),

      updateSession: (threadId, patch) =>
        set((s) => ({
          sessions: s.sessions.map((item) =>
            item.threadId === threadId
              ? { ...item, ...patch, lastActiveAt: Date.now() }
              : item
          ),
        })),

      addMessage: (threadId, msg) =>
        set((s) => ({
          sessions: s.sessions.map((item) =>
            item.threadId === threadId
              ? { ...item, messages: [...item.messages, msg] }
              : item
          ),
        })),

      updateMessage: (threadId, msgId, patch) =>
        set((s) => ({
          sessions: s.sessions.map((item) =>
            item.threadId === threadId
              ? {
                  ...item,
                  messages: item.messages.map((m) =>
                    m.id === msgId ? { ...m, ...patch } : m
                  ),
                }
              : item
          ),
        })),

      appendEvent: (threadId, ev) =>
        set((s) => ({
          sessions: s.sessions.map((item) => {
            if (item.threadId !== threadId) return item;
            const messages = [...item.messages];
            // 追加到最后一条助手消息（即当前运行任务的承载消息）
            for (let i = messages.length - 1; i >= 0; i -= 1) {
              if (messages[i].role === "assistant") {
                messages[i] = {
                  ...messages[i],
                  events: [...messages[i].events, ev],
                };
                break;
              }
            }
            return { ...item, messages };
          }),
        })),

      updateLastAssistantFiles: (threadId, files) =>
        set((s) => ({
          sessions: s.sessions.map((item) => {
            if (item.threadId !== threadId) return item;
            const messages = [...item.messages];
            for (let i = messages.length - 1; i >= 0; i -= 1) {
              if (messages[i].role === "assistant") {
                messages[i] = { ...messages[i], files };
                break;
              }
            }
            return { ...item, messages };
          }),
        })),

      deleteSession: (threadId) =>
        set((s) => ({
          sessions: s.sessions.filter((item) => item.threadId !== threadId),
          activeThreadId:
            s.activeThreadId === threadId ? null : s.activeThreadId,
        })),
    }),
    {
      name: "dra.sessions.v1",
      // 只持久化数据，不持久化函数
      partialize: (s) => ({
        sessions: s.sessions,
        activeThreadId: s.activeThreadId,
      }),
    }
  )
);
