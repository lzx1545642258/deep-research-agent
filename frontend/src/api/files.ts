import { http, API_BASE } from "./client";
import type { FileEntry, FileListResponse } from "./types";

/**
 * 列出输出目录（output/）下的产物文件（递归，mtime 倒序）。
 * path 必须原样使用后端返回的绝对路径，前端不得自行拼接。
 */
export async function listFiles(path: string): Promise<FileEntry[]> {
  const { data } = await http.get<FileListResponse>("/files", {
    params: { path },
  });
  return data.files;
}

/** 构造下载地址（预览 iframe / <a> 下载 / fetch 文本预览共用） */
export function downloadUrl(path: string): string {
  return `${API_BASE}/download?path=${encodeURIComponent(path)}`;
}

/** 拉取 Markdown 文件文本，用于页内预览 */
export async function fetchMarkdownPreview(path: string): Promise<string> {
  const resp = await fetch(downloadUrl(path));
  if (!resp.ok) {
    throw new Error(`预览失败 (${resp.status})`);
  }
  return resp.text();
}
