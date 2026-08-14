import type { MonitorEvent } from "./types";

export type WsStatus =
  | "idle"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "closed";

const HEARTBEAT_MS = 25_000; // 与后端约定：客户端发任意文本心跳，服务端回 pong
const MAX_RECONNECT_DELAY_MS = 30_000;

function buildWsUrl(threadId: string): string {
  const wsBase = import.meta.env.VITE_WS_BASE;
  if (wsBase) {
    return `${wsBase.replace(/\/$/, "")}/ws/${threadId}`;
  }
  // 同源：开发环境由 Vite 代理 /ws → ws://localhost:8000
  const proto = window.location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${window.location.host}/ws/${threadId}`;
}

export interface WsClientOptions {
  threadId: string;
  onEvent?: (ev: MonitorEvent) => void;
  onStatusChange?: (status: WsStatus) => void;
}

/**
 * 单个会话的 WebSocket 客户端：心跳 + 指数退避重连。
 * 注意：后端按 thread_id 只保留一个连接，同一会话必须单实例。
 */
export class WsClient {
  private ws: WebSocket | null = null;
  private readonly threadId: string;
  private readonly opts: WsClientOptions;
  private status: WsStatus = "idle";
  private heartbeatTimer: number | null = null;
  private reconnectTimer: number | null = null;
  private reconnectAttempts = 0;
  private manuallyClosed = false;

  constructor(opts: WsClientOptions) {
    this.threadId = opts.threadId;
    this.opts = opts;
  }

  get currentStatus(): WsStatus {
    return this.status;
  }

  /** 复用连接时更新回调（同 threadId 二次 connect） */
  setHandlers(handlers: { onEvent?: (ev: MonitorEvent) => void; onStatusChange?: (s: WsStatus) => void }): void {
    if (handlers.onEvent) this.opts.onEvent = handlers.onEvent;
    if (handlers.onStatusChange) this.opts.onStatusChange = handlers.onStatusChange;
  }

  connect(): void {
    this.manuallyClosed = false;
    this.open();
  }

  close(): void {
    this.manuallyClosed = true;
    this.stopHeartbeat();
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
    this.setStatus("closed");
  }

  private open(): void {
    const url = buildWsUrl(this.threadId);
    this.setStatus(this.ws ? "reconnecting" : "connecting");
    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.reconnectAttempts = 0;
      this.setStatus("connected");
      this.startHeartbeat();
    };

    ws.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data as string) as MonitorEvent;
        if (data && data.type === "monitor_event") {
          this.opts.onEvent?.(data);
        }
      } catch {
        // 非 JSON 帧（如 pong 文本）直接忽略
      }
    };

    ws.onclose = () => {
      this.stopHeartbeat();
      if (this.manuallyClosed) {
        this.setStatus("closed");
        return;
      }
      this.scheduleReconnect();
    };

    ws.onerror = () => {
      // onclose 会随后触发，统一走重连逻辑
    };
  }

  private scheduleReconnect(): void {
    const delay = Math.min(
      1000 * 2 ** this.reconnectAttempts,
      MAX_RECONNECT_DELAY_MS
    );
    this.reconnectAttempts += 1;
    this.setStatus("reconnecting");
    this.reconnectTimer = window.setTimeout(() => this.open(), delay);
  }

  private startHeartbeat(): void {
    this.stopHeartbeat();
    this.heartbeatTimer = window.setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send("ping");
      }
    }, HEARTBEAT_MS);
  }

  private stopHeartbeat(): void {
    if (this.heartbeatTimer !== null) {
      window.clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
  }

  private setStatus(status: WsStatus): void {
    this.status = status;
    this.opts.onStatusChange?.(status);
  }
}

export interface WsHandlers {
  onEvent: (ev: MonitorEvent) => void;
  onStatusChange: (status: WsStatus) => void;
}

/**
 * 会话级 WebSocket 管理器（单例）：
 * - 每个 threadId 维护一条独立连接，多个会话可同时保持连接并各自接收事件；
 * - connect() 幂等：同 threadId 复用已有连接并返回就绪 Promise，
 *   解决「新建会话后先连接再发任务」的时序问题；
 * - 断开某个会话连接时不影响其他会话（close 仅作用于指定 threadId）。
 */
class WsManager {
  private clients = new Map<string, WsClient>();

  get currentThreadId(): string | null {
    // 兼容旧调用：返回最近一次 connect 的 threadId
    return this._lastThreadId;
  }
  private _lastThreadId: string | null = null;

  /** 某会话是否已存在活跃连接 */
  isConnected(threadId: string): boolean {
    return this.clients.get(threadId)?.currentStatus === "connected";
  }

  getStatus(threadId: string): WsStatus {
    return this.clients.get(threadId)?.currentStatus ?? "idle";
  }

  async connect(threadId: string, handlers: WsHandlers): Promise<void> {
    this._lastThreadId = threadId;
    const existing = this.clients.get(threadId);
    if (existing) {
      // 复用连接，仅更新事件回调
      existing.setHandlers(handlers);
      handlers.onStatusChange(existing.currentStatus);
      await this.waitConnected(threadId, existing);
      return;
    }

    const client = new WsClient({
      threadId,
      onEvent: (ev) => handlers.onEvent(ev),
      onStatusChange: (s) => handlers.onStatusChange(s),
    });
    this.clients.set(threadId, client);
    client.connect();
    await this.waitConnected(threadId, client);
  }

  /** 断开指定会话的连接（不传则断开全部） */
  close(threadId?: string): void {
    if (threadId) {
      const client = this.clients.get(threadId);
      if (client) {
        client.close();
        this.clients.delete(threadId);
      }
      return;
    }
    for (const client of this.clients.values()) {
      client.close();
    }
    this.clients.clear();
    this._lastThreadId = null;
  }

  /** 等待某会话连接就绪（上限 8s，超时视为失败） */
  private waitConnected(threadId: string, client: WsClient): Promise<void> {
    return new Promise((resolve, reject) => {
      const deadline = Date.now() + 8000;
      const tick = () => {
        if (this.clients.get(threadId) !== client) {
          reject(new Error("WebSocket 连接已切换"));
          return;
        }
        if (client.currentStatus === "connected") {
          resolve();
          return;
        }
        if (client.currentStatus === "closed") {
          reject(new Error("WebSocket 连接已关闭"));
          return;
        }
        if (Date.now() > deadline) {
          reject(new Error("WebSocket 连接超时"));
          return;
        }
        window.setTimeout(tick, 150);
      };
      tick();
    });
  }
}

export const wsManager = new WsManager();
