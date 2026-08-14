import { useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { App } from "antd";
import { ApiError } from "../api/client";
import { cancelTask, startTask } from "../api/task";
import { uploadFiles } from "../api/upload";
import { wsManager } from "../api/ws";
import type { ChatMessage } from "../api/types";
import { useSessionStore } from "../stores/sessionStore";
import { useTaskStore } from "../stores/taskStore";
import { makeWsHandlers } from "./wsHandlers";
import { truncate, uid } from "../utils/format";

function errMsg(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return String(e);
}

/**
 * 任务编排：提交问题（可附带附件）、取消任务。
 * - 新会话：创建会话并跳转 /chat/:id，先连接 WS 再启动任务；
 * - 已有会话：复用 thread_id（后端会取消旧任务并基于 checkpointer 记忆继续）。
 */
export function useTaskRunner() {
  const { message } = App.useApp();
  const navigate = useNavigate();

  const run = useCallback(
    async (query: string, files?: File[], threadId?: string) => {
      const trimmed = query.trim();
      if (!trimmed) return;

      // 1. 确定会话：新会话则创建并跳转
      let tid: string;
      const existing = threadId
        ? useSessionStore.getState().getSession(threadId)
        : undefined;
      if (existing) {
        tid = threadId as string;
        useSessionStore.getState().setActive(tid);
      } else {
        tid = useSessionStore.getState().createSession(trimmed).threadId;
        navigate(`/chat/${tid}`, { replace: true });
      }

      // 2. 附件上传（先于任务启动，后端按 thread_id 落盘）
      if (files && files.length > 0) {
        useTaskStore.getState().setUploadProgress(tid, 1);
        try {
          await uploadFiles(files, tid, (p) =>
            useTaskStore.getState().setUploadProgress(tid, p)
          );
        } catch (e) {
          useTaskStore.getState().setUploadProgress(tid, 0);
          message.error(`附件上传失败：${errMsg(e)}`);
          return;
        }
        useTaskStore.getState().setUploadProgress(tid, 0);
      }

      // 3. 建立实时连接（任务启动前，避免错过 session_created）
      try {
        await wsManager.connect(tid, makeWsHandlers(tid));
      } catch (e) {
        message.warning(`实时连接未就绪（${errMsg(e)}），任务仍将启动，进度可能延迟显示`);
      }

      // 4. 写入消息骨架：用户消息 + 助手消息（streaming）
      const userMsg: ChatMessage = {
        id: uid(),
        role: "user",
        content: trimmed,
        status: "done",
        events: [],
      };
      const assistantMsg: ChatMessage = {
        id: uid(),
        role: "assistant",
        content: "",
        status: "streaming",
        events: [],
      };
      const st = useSessionStore.getState();
      st.updateSession(tid, {
        status: "running",
        title:
          st.getSession(tid)?.title === "未命名会话"
            ? truncate(trimmed, 30)
            : undefined,
      });
      st.addMessage(tid, userMsg);
      st.addMessage(tid, assistantMsg);
      useTaskStore.getState().beginRun(tid, assistantMsg.id);

      // 5. 启动后台任务（立即返回；执行轨迹由 WS 推送）
      try {
        await startTask(trimmed, tid);
        useTaskStore.getState().touchEvent(tid);
      } catch (e) {
        const msg = errMsg(e);
        useTaskStore.getState().markError(tid, msg);
        st.updateSession(tid, { status: "error" });
        st.updateMessage(tid, assistantMsg.id, {
          status: "error",
          error: msg,
        });
        message.error(`任务启动失败：${msg}`);
      }
    },
    [navigate, message]
  );

  const cancel = useCallback(
    async (threadId: string) => {
      const task = useTaskStore.getState();
      const run = task.getRun(threadId);
      if (run.status !== "running") return;
      task.markCancelling(threadId);

      // 取消接口可能返回 cancelling（底层阻塞中），轮询直到终态或超时
      for (let attempt = 0; attempt < 6; attempt += 1) {
        if (useTaskStore.getState().getRun(threadId).status !== "cancelling") break; // WS 事件已置终态
        try {
          const resp = await cancelTask(threadId);
          if (resp.status === "cancelled") {
            useTaskStore.getState().markCancelled(threadId);
            useSessionStore.getState().updateSession(threadId, {
              status: "cancelled",
            });
            // 收尾助手消息：停止后研究过程/加载态立即消失，不依赖 WS 事件兜底
            if (run.messageId) {
              useSessionStore.getState().updateMessage(threadId, run.messageId, {
                status: "done",
              });
            }
            return;
          }
        } catch (e) {
          if (e instanceof ApiError && e.status === 404) {
            // 任务已结束：取消接口不再登记
            useTaskStore.getState().markCancelled(threadId);
            useSessionStore.getState().updateSession(threadId, {
              status: "done",
            });
            if (run.messageId) {
              useSessionStore.getState().updateMessage(threadId, run.messageId, {
                status: "done",
              });
            }
            return;
          }
          message.error(`取消失败：${errMsg(e)}`);
          return;
        }
        // cancelling：等 WS 的 task_cancelled 事件，2s 后重试
        await new Promise((r) => setTimeout(r, 2000));
      }
    },
    [message]
  );

  return { run, cancel };
}
