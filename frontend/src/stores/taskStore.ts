import { create } from "zustand";
import type { WsStatus } from "../api/ws";

export type TaskRunStatus =
  | "idle"
  | "running"
  | "cancelling"
  | "cancelled"
  | "done"
  | "error";

/**
 * 单个会话（threadId）的任务运行状态。
 * 每个会话独立一套状态，多会话可并行运行互不干扰。
 */
export interface TaskRun {
  /** 当前承载运行的助手消息 id（事件归属） */
  messageId: string | null;
  status: TaskRunStatus;
  socketStatus: WsStatus;
  /** 本次运行开始时间，用于忽略旧任务被取消的迟到事件 */
  begunAt: number | null;
  /** 最后一条事件时间，用于「无事件空闲 → 推断完成」 */
  lastEventAt: number | null;
  error?: string;
  /** 附件上传进度（0-100），>0 表示上传中 */
  uploadProgress: number;
}

interface TaskState {
  /** 会话维度任务状态：threadId -> TaskRun */
  runs: Record<string, TaskRun>;

  /** 获取/创建某个会话的运行状态（缺省返回 idle 初值） */
  getRun: (threadId: string) => TaskRun;
  /** 更新某个会话的运行状态（部分字段合并） */
  updateRun: (threadId: string, patch: Partial<TaskRun>) => void;
  /** 清理某个会话的运行状态（会话删除或任务终态回收时调用） */
  clearRun: (threadId: string) => void;

  beginRun: (threadId: string, messageId: string) => void;
  setSocketStatus: (threadId: string, status: WsStatus) => void;
  markCancelling: (threadId: string) => void;
  markCancelled: (threadId: string) => void;
  markDone: (threadId: string) => void;
  markError: (threadId: string, message: string) => void;
  touchEvent: (threadId: string) => void;
  setUploadProgress: (threadId: string, percent: number) => void;
}

function createEmptyRun(): TaskRun {
  return {
    messageId: null,
    status: "idle",
    socketStatus: "idle",
    begunAt: null,
    lastEventAt: null,
    error: undefined,
    uploadProgress: 0,
  };
}

export const useTaskStore = create<TaskState>((set, get) => ({
  runs: {},

  getRun: (threadId) => get().runs[threadId] ?? createEmptyRun(),

  updateRun: (threadId, patch) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: { ...(s.runs[threadId] ?? createEmptyRun()), ...patch },
      },
    })),

  clearRun: (threadId) =>
    set((s) => {
      if (!(threadId in s.runs)) return s;
      const runs = { ...s.runs };
      delete runs[threadId];
      return { runs };
    }),

  beginRun: (threadId, messageId) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          messageId,
          status: "running",
          socketStatus: s.runs[threadId]?.socketStatus ?? "idle",
          begunAt: Date.now(),
          lastEventAt: Date.now(),
          error: undefined,
          uploadProgress: 0,
        },
      },
    })),

  setSocketStatus: (threadId, socketStatus) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          socketStatus,
        },
      },
    })),

  markCancelling: (threadId) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          status: "cancelling",
        },
      },
    })),

  markCancelled: (threadId) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          status: "cancelled",
          lastEventAt: Date.now(),
        },
      },
    })),

  markDone: (threadId) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          status: "done",
          lastEventAt: Date.now(),
        },
      },
    })),

  markError: (threadId, error) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          status: "error",
          error,
          lastEventAt: Date.now(),
        },
      },
    })),

  touchEvent: (threadId) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          lastEventAt: Date.now(),
        },
      },
    })),

  setUploadProgress: (threadId, uploadProgress) =>
    set((s) => ({
      runs: {
        ...s.runs,
        [threadId]: {
          ...(s.runs[threadId] ?? createEmptyRun()),
          uploadProgress,
        },
      },
    })),
}));

/** 运行开始后 N 毫秒内的 task_cancelled 视为「旧任务被覆盖」的迟到事件 */
export const CANCEL_ECHO_IGNORE_MS = 3000;
/** 运行中无任何事件超过该时长，推断任务已结束（后端无完成事件） */
export const IDLE_DONE_MS = 60_000;
