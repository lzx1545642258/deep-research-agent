import { http } from "./client";
import type { CancelResponse, TaskStartResponse } from "./types";

/** 启动一次多智能体调研任务（后台执行，立即返回） */
export async function startTask(
  query: string,
  threadId: string
): Promise<TaskStartResponse> {
  const { data } = await http.post<TaskStartResponse>("/task", {
    query,
    thread_id: threadId,
  });
  return data;
}

/**
 * 取消指定会话的后台任务。
 * 可能返回 404（任务不存在或已结束）——由调用方捕获处理。
 */
export async function cancelTask(threadId: string): Promise<CancelResponse> {
  const { data } = await http.post<CancelResponse>(
    `/task/${encodeURIComponent(threadId)}/cancel`
  );
  return data;
}
