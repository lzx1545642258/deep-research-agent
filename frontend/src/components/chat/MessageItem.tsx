import { Space, Spin, Typography } from "antd";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { ChatMessage } from "../../api/types";
import ProgressPanel from "../progress/ProgressPanel";
import FilePanel from "../files/FilePanel";

/** 单条消息：用户气泡 / 助手（Markdown + 研究过程 + 产物文件） */
export default function MessageItem({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div
        style={{
          display: "flex",
          justifyContent: "flex-end",
          margin: "12px 0",
        }}
      >
        <div
          style={{
            maxWidth: "78%",
            background: "#1677ff",
            color: "#fff",
            borderRadius: 12,
            padding: "8px 14px",
            whiteSpace: "pre-wrap",
            wordBreak: "break-word",
            fontSize: 14,
            lineHeight: 1.6,
          }}
        >
          {message.content}
        </div>
      </div>
    );
  }

  const running = message.status === "streaming";

  return (
    <div style={{ margin: "12px 0" }}>
      <div className="assistant-bubble">
        {/* 研究过程：置于最终结果上方（先过程、后结论） */}
        {message.events.length > 0 ? (
          <div style={{ marginBottom: 8 }}>
            <ProgressPanel events={message.events} running={running} />
          </div>
        ) : null}

        {message.content ? (
          <div className="markdown-body">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        ) : running ? (
          <Space>
            <Spin size="small" />
            <Typography.Text type="secondary">
              研究进行中，正在收集信息并生成报告…
            </Typography.Text>
          </Space>
        ) : null}

        {message.error ? (
          <Typography.Text type="danger" style={{ display: "block", marginTop: 8 }}>
            {message.error}
          </Typography.Text>
        ) : null}

        {message.files && message.files.length > 0 ? (
          <div style={{ marginTop: 8 }}>
            <Typography.Text strong style={{ fontSize: 13 }}>
              📄 生成文件
            </Typography.Text>
            <FilePanel files={message.files} />
          </div>
        ) : null}
      </div>
    </div>
  );
}
