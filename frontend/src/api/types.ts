/**
 * 与后端 FastAPI 契约对齐的类型定义。
 * 依据：app/api/server.py、app/api/monitor.py、app/agent/main_agent.py
 */

// ---------- HTTP ----------

export interface TaskStartResponse {
  status: "started";
  thread_id: string;
}

export interface CancelResponse {
  status: "cancelled" | "cancelling";
  thread_id: string;
  message?: string;
}

export interface UploadResponse {
  status: "uploaded";
  files: string[];
}

export interface FileEntry {
  name: string; // 文件名（含扩展名）
  type: "file";
  path: string; // 服务端绝对路径，必须原样透传回 /api/files 与 /api/download
  size: number; // 字节
  mtime: number; // 修改时间（unix 秒）
}

export interface FileListResponse {
  files: FileEntry[];
}

// ---------- WebSocket ----------

export type MonitorEventType =
  | "session_created"
  | "tool_start"
  | "assistant_call"
  | "task_result"
  | "task_cancelled"
  | "error";

export interface MonitorEvent {
  type: "monitor_event";
  event: MonitorEventType;
  message: string;
  data: Record<string, unknown>;
  timestamp: string; // ISO 8601
}

// ---------- 前端内部消息模型 ----------

export type MessageRole = "user" | "assistant";
export type MessageStatus = "streaming" | "done" | "error";

export interface ChatMessage {
  id: string;
  role: MessageRole;
  content: string;
  status: MessageStatus;
  error?: string;
  events: MonitorEvent[]; // 研究过程事件（按时间序）
  files?: FileEntry[]; // 该轮任务产出的文件快照
}
