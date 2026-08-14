import type { MonitorEvent } from "../api/types";
import type { WsHandlers } from "../api/ws";
import { useSessionStore } from "../stores/sessionStore";
import {
  CANCEL_ECHO_IGNORE_MS,
  useTaskStore,
} from "../stores/taskStore";

/**
 * 构造指定会话的 WebSocket 事件处理器（与页面/任务编排共用同一套逻辑）。
 * 事件 → 会话消息/任务状态机的唯一入口。
 */
export function makeWsHandlers(threadId: string): WsHandlers {
  return {
    onStatusChange: (status) => {
      useTaskStore.getState().setSocketStatus(threadId, status);
    },

    onEvent: (ev: MonitorEvent) => {
      const task = useTaskStore.getState();
      const session = useSessionStore.getState();
      const run = task.getRun(threadId);

      // 所有事件都追加到当前助手消息的研究过程时间线
      session.appendEvent(threadId, ev);

      switch (ev.event) {
        case "session_created": {
          const dir = ev.data.path;
          if (typeof dir === "string" && dir) {
            session.updateSession(threadId, { sessionDir: dir });
          }
          break;
        }

        case "task_result": {
          const result = ev.data.result;
          if (typeof result === "string" && run.messageId) {
            // 后端上报的是整轮完整文本，以后到者为准（替换而非追加）
            session.updateMessage(threadId, run.messageId, {
              content: result,
              status: "done",
            });
          }
          // task_result 是后端明确的任务完成信号，立即结束运行态，
          // 避免停止按钮要等 60s 空闲推断才恢复为发送按钮
          task.markDone(threadId);
          session.updateSession(threadId, { status: "done" });
          break;
        }

        case "task_cancelled": {
          // 新任务启动后极短时间内收到旧任务的取消事件（同 thread_id 覆盖），忽略
          if (
            run.begunAt &&
            Date.now() - run.begunAt < CANCEL_ECHO_IGNORE_MS
          ) {
            break;
          }
          task.markCancelled(threadId);
          session.updateSession(threadId, { status: "cancelled" });
          if (run.messageId) {
            session.updateMessage(threadId, run.messageId, {
              status: "done",
            });
          }
          break;
        }

        case "error": {
          task.markError(threadId, ev.message);
          session.updateSession(threadId, { status: "error" });
          if (run.messageId) {
            session.updateMessage(threadId, run.messageId, {
              status: "error",
              error: ev.message,
            });
          }
          break;
        }
      }

      task.touchEvent(threadId);
    },
  };
}
