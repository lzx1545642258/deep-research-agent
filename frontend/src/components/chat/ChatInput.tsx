import { forwardRef, useImperativeHandle, useRef, useState } from "react";
import {
  App,
  Button,
  Input,
  Progress,
  Space,
  Typography,
  Upload,
  type UploadFile,
} from "antd";
import type { TextAreaRef } from "antd/es/input/TextArea";
import { PaperClipOutlined, SendOutlined, StopOutlined } from "@ant-design/icons";
import { useTaskRunner } from "../../hooks/useTaskRunner";
import { useSessionStore } from "../../stores/sessionStore";
import { useTaskStore } from "../../stores/taskStore";
import { useUiStore } from "../../stores/uiStore";

const { TextArea } = Input;

interface Props {
  threadId?: string;
}

export interface ChatInputHandle {
  focus: () => void;
}

/**
 * 底部输入区：附件上传 + 多行输入 + 发送/取消。
 * - 运行中禁止发送，仅可取消；
 * - Enter 发送 / Shift+Enter 换行；
 * - 运行中再次发送会弹确认（后端将取消旧任务并复用会话记忆）；
 * - 文本草稿存于 uiStore，欢迎页卡片可把示例提示词填入并聚焦输入框。
 */
const ChatInput = forwardRef<ChatInputHandle, Props>(function ChatInput(
  { threadId },
  ref
) {
  const { modal } = App.useApp();
  const { run, cancel } = useTaskRunner();

  const textAreaRef = useRef<TextAreaRef>(null);
  const [fileList, setFileList] = useState<UploadFile[]>([]);

  const draft = useUiStore((s) => s.inputDraft);
  const setDraft = useUiStore((s) => s.setInputDraft);

  useImperativeHandle(ref, () => ({
    focus: () => textAreaRef.current?.focus(),
  }));

  const taskStatus = useTaskStore((s) =>
    threadId ? (s.runs[threadId]?.status ?? "idle") : "idle"
  );
  const uploadProgress = useTaskStore((s) =>
    threadId ? (s.runs[threadId]?.uploadProgress ?? 0) : 0
  );
  const session = useSessionStore((s) =>
    threadId ? s.sessions.find((x) => x.threadId === threadId) : undefined
  );

  // 运行中 = 任务状态机在跑，或页面重载后残留的 running 会话（任务状态机为 idle）
  const running =
    taskStatus === "running" ||
    taskStatus === "cancelling" ||
    (session?.status === "running" && taskStatus === "idle");
  const sendEnabled = !running && (draft.trim().length > 0 || fileList.length > 0);

  const doSend = async () => {
    if (!sendEnabled) return;
    const files = fileList
      .map((f) => f.originFileObj)
      .filter((f): f is NonNullable<typeof f> => Boolean(f));
    const query = draft.trim() || "请基于上传的附件进行分析并生成调研报告";
    setDraft("");
    setFileList([]);
    await run(query, files, threadId);
  };

  const handleSend = () => {
    if (running) {
      modal.confirm({
        title: "当前任务仍在进行中",
        content:
          "继续发送将取消当前任务，并基于该会话的上下文开始新的调研。确定继续吗？",
        okText: "继续",
        cancelText: "取消",
        onOk: () => void doSend(),
      });
      return;
    }
    void doSend();
  };

  return (
    <div
      style={{
        borderTop: "1px solid #f0f0f0",
        padding: "12px 24px 16px",
        background: "#fff",
      }}
    >
      {uploadProgress > 0 ? (
        <Progress percent={uploadProgress} size="small" style={{ marginBottom: 8 }} />
      ) : null}

      {fileList.length > 0 ? (
        <Upload
          multiple
          beforeUpload={() => false}
          fileList={fileList}
          onChange={({ fileList: list }) => setFileList(list)}
          maxCount={10}
          accept=".md,.docx,.pdf,.xlsx,.xls,.txt,.csv"
          style={{ marginBottom: 8 }}
        />
      ) : null}

      <Space.Compact style={{ width: "100%", alignItems: "flex-end" }}>
        <Upload
          multiple
          beforeUpload={() => false}
          fileList={fileList}
          onChange={({ fileList: list }) => setFileList(list)}
          maxCount={10}
          accept=".md,.docx,.pdf,.xlsx,.xls,.txt,.csv"
          showUploadList={false}
          disabled={running}
        >
          <Button
            icon={<PaperClipOutlined />}
            title="上传附件（md/docx/pdf/xlsx 等）"
            disabled={running}
          />
        </Upload>

        <TextArea
          ref={textAreaRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="输入调研问题，例如：查询药品阿莫西林的库存与销售情况，并生成 Markdown 报告"
          autoSize={{ minRows: 1, maxRows: 6 }}
          style={{ flex: 1 }}
          onPressEnter={(e) => {
            if (!e.shiftKey) {
              e.preventDefault();
              if (!running) void doSend();
            }
          }}
        />

        {running ? (
          <Button
            danger
            icon={<StopOutlined />}
            loading={taskStatus === "cancelling"}
            onClick={() => {
              if (threadId) void cancel(threadId);
            }}
          >
            {taskStatus === "cancelling" ? "取消中" : "停止"}
          </Button>
        ) : (
          <Button
            type="primary"
            icon={<SendOutlined />}
            disabled={!sendEnabled}
            onClick={handleSend}
          >
            发送
          </Button>
        )}
      </Space.Compact>

      <Typography.Text
        type="secondary"
        style={{ fontSize: 12, display: "block", marginTop: 6 }}
      >
        Enter 发送 · Shift+Enter 换行 · 支持上传 md / docx / pdf / xlsx 附件
      </Typography.Text>
    </div>
  );
});

export default ChatInput;
