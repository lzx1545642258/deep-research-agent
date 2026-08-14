import { useEffect } from "react";
import { App } from "antd";
import { wsManager } from "../api/ws";
import { useSessionStore } from "../stores/sessionStore";
import { useTaskStore } from "../stores/taskStore";
import { makeWsHandlers } from "./wsHandlers";

/**
 * 让当前路由会话的 WebSocket 保持连接（事件自动写入 stores）。
 * - 无 threadId（新会话模式）时不连接，首次发送由 useTaskRunner 建立；
 * - threadId 变化时自动切换连接；
 * - 连接失败给出提示（任务仍可通过 HTTP 启动，进度延迟显示）。
 */
export function useSessionSocket(threadId?: string): void {
  const { message } = App.useApp();

  useEffect(() => {
    if (!threadId) return;

    let cancelled = false;
    wsManager
      .connect(threadId, makeWsHandlers(threadId))
      .catch((e: Error) => {
        if (!cancelled) {
          message.warning(`实时连接不可用：${e.message}，进度可能延迟显示`);
        }
      });

    return () => {
      cancelled = true;
      // 切会话时：只有非 running 的会话才断开连接；
      // 运行中的会话保持连接，事件继续写入 store（前端可并行多个会话）。
      const run = useTaskStore.getState().getRun(threadId);
      const session = useSessionStore.getState().getSession(threadId);
      const stillRunning =
        run.status === "running" ||
        run.status === "cancelling" ||
        (session?.status === "running" && run.status === "idle");

      if (!stillRunning) {
        wsManager.close(threadId);
        useTaskStore.getState().setSocketStatus(threadId, "closed");
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [threadId]);
}
