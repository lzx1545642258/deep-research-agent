import { http } from "./client";
import type { UploadResponse } from "./types";

/**
 * 上传附件到指定会话（后端保存到 updated/session_{thread_id}）。
 * multipart 字段：files[] + thread_id
 */
export async function uploadFiles(
  files: File[],
  threadId: string,
  onProgress?: (percent: number) => void
): Promise<UploadResponse> {
  const form = new FormData();
  for (const file of files) {
    form.append("files", file);
  }
  form.append("thread_id", threadId);

  const { data } = await http.post<UploadResponse>("/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100));
      }
    },
  });
  return data;
}
