import { useEffect, useState } from "react";
import { Modal, Spin, Typography } from "antd";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { FileEntry } from "../../api/types";
import { downloadUrl, fetchMarkdownPreview } from "../../api/files";

interface Props {
  entry: FileEntry | null;
  open: boolean;
  onClose: () => void;
}

/**
 * 产物文件预览：md 拉取文本渲染；pdf 用 fetch 转 blob 生成 objectURL 内嵌预览
 * （后端下载响应带 attachment 头，直接 iframe 引用可能触发下载而非渲染）。
 */
export default function FilePreviewModal({ entry, open, onClose }: Props) {
  const [markdown, setMarkdown] = useState<string>("");
  const [pdfUrl, setPdfUrl] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string>("");

  const isPdf = entry?.name.toLowerCase().endsWith(".pdf") ?? false;

  useEffect(() => {
    if (!open || !entry) return;
    setError("");
    if (isPdf) {
      setLoading(true);
      fetch(downloadUrl(entry.path))
        .then((resp) => {
          if (!resp.ok) throw new Error(`预览失败 (${resp.status})`);
          return resp.blob();
        })
        .then((blob) => setPdfUrl(URL.createObjectURL(blob)))
        .catch((e: Error) => setError(e.message))
        .finally(() => setLoading(false));
      return;
    }
    setLoading(true);
    fetchMarkdownPreview(entry.path)
      .then((text) => setMarkdown(text))
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, entry, isPdf]);

  useEffect(() => {
    return () => {
      if (pdfUrl) URL.revokeObjectURL(pdfUrl);
    };
  }, [pdfUrl]);

  return (
    <Modal
      open={open}
      onCancel={onClose}
      footer={null}
      width={820}
      title={entry?.name ?? "预览"}
      destroyOnHidden
    >
      {entry && isPdf ? (
        <iframe
          src={pdfUrl}
          title={entry.name}
          style={{ width: "100%", height: "72vh", border: "none" }}
        />
      ) : loading ? (
        <div style={{ textAlign: "center", padding: 48 }}>
          <Spin />
          <div style={{ marginTop: 12, color: "rgba(0,0,0,0.45)" }}>加载中…</div>
        </div>
      ) : error ? (
        <Typography.Text type="danger">{error}</Typography.Text>
      ) : (
        <div className="markdown-body" style={{ maxHeight: "72vh", overflowY: "auto" }}>
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdown}</ReactMarkdown>
        </div>
      )}
    </Modal>
  );
}
