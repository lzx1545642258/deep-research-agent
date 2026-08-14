import dayjs from "dayjs";

/** 字节数 → 可读大小 */
export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(
    units.length - 1,
    Math.floor(Math.log(bytes) / Math.log(1024))
  );
  const value = bytes / 1024 ** i;
  return `${value >= 100 || i === 0 ? Math.round(value) : value.toFixed(1)} ${units[i]}`;
}

/** ISO 时间戳 → HH:mm:ss */
export function formatTime(iso: string): string {
  return dayjs(iso).format("HH:mm:ss");
}

/** 时间戳 → 侧栏展示（今天显示 HH:mm，否则 MM-DD） */
export function formatSessionTime(ts: number): string {
  const d = dayjs(ts);
  return d.isSame(dayjs(), "day") ? d.format("HH:mm") : d.format("MM-DD");
}

/** 截断字符串 */
export function truncate(text: string, max: number): string {
  const t = text.replace(/\s+/g, " ").trim();
  return t.length > max ? `${t.slice(0, max)}…` : t;
}

/** 事件参数摘要（JSON 截断，供进度面板展示） */
export function summarizeArgs(args: Record<string, unknown> | undefined): string {
  if (!args || Object.keys(args).length === 0) return "";
  try {
    const text = JSON.stringify(args);
    return text.length > 200 ? `${text.slice(0, 200)}…` : text;
  } catch {
    return "";
  }
}

/** 生成唯一 id（兼容非安全上下文） */
export function uid(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `id-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}
