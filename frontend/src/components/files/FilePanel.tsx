import { useState } from "react";
import dayjs from "dayjs";
import { Button, Empty, List, Space, Typography } from "antd";
import {
  DownloadOutlined,
  EyeOutlined,
  FileMarkdownOutlined,
  FileOutlined,
  FilePdfOutlined,
} from "@ant-design/icons";
import type { FileEntry } from "../../api/types";
import { downloadUrl } from "../../api/files";
import { formatBytes } from "../../utils/format";
import FilePreviewModal from "./FilePreviewModal";

function FileIcon({ name }: { name: string }) {
  const lower = name.toLowerCase();
  if (lower.endsWith(".md")) {
    return <FileMarkdownOutlined style={{ color: "#1677ff" }} />;
  }
  if (lower.endsWith(".pdf")) {
    return <FilePdfOutlined style={{ color: "#f5222d" }} />;
  }
  return <FileOutlined style={{ color: "#8c8c8c" }} />;
}

/** 产物文件列表：预览（md/pdf 页内）/ 下载 */
export default function FilePanel({
  files,
  loading,
}: {
  files: FileEntry[];
  loading?: boolean;
}) {
  const [preview, setPreview] = useState<FileEntry | null>(null);

  return (
    <>
      <List
        size="small"
        loading={loading}
        dataSource={files}
        locale={{
          emptyText: (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="暂无产物文件"
            />
          ),
        }}
        renderItem={(f) => (
          <List.Item
            actions={[
              <Button
                key="preview"
                type="link"
                size="small"
                icon={<EyeOutlined />}
                onClick={() => setPreview(f)}
              >
                预览
              </Button>,
              <a key="download" href={downloadUrl(f.path)} download={f.name}>
                <Button type="link" size="small" icon={<DownloadOutlined />}>
                  下载
                </Button>
              </a>,
            ]}
          >
            <List.Item.Meta
              avatar={
                <span style={{ fontSize: 22 }}>
                  <FileIcon name={f.name} />
                </span>
              }
              title={
                <Typography.Text ellipsis style={{ maxWidth: 420 }}>
                  {f.name}
                </Typography.Text>
              }
              description={
                <Space size={12}>
                  <span>{formatBytes(f.size)}</span>
                  <span>
                    {dayjs(f.mtime * 1000).format("YYYY-MM-DD HH:mm")}
                  </span>
                </Space>
              }
            />
          </List.Item>
        )}
      />
      <FilePreviewModal
        entry={preview}
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
      />
    </>
  );
}
