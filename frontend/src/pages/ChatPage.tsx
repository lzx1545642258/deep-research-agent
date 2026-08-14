import { useCallback, useEffect, useRef } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { App, Button, Card, Space, Tag, Typography } from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import { listFiles } from "../api/files";
import { useSessionStore } from "../stores/sessionStore";
import { IDLE_DONE_MS, useTaskStore } from "../stores/taskStore";
import { useUiStore } from "../stores/uiStore";
import { useSessionSocket } from "../hooks/useSessionSocket";
import MessageList from "../components/chat/MessageList";
import ChatInput, { type ChatInputHandle } from "../components/chat/ChatInput";

/** 能力卡片：每个智能体的一项核心功能 + 示例提示词 */
interface CapabilityCard {
  icon: string;
  title: string;
  desc: string;
  prompt: string;
}

const CAPABILITY_CARDS: CapabilityCard[] = [
  {
    icon: "🌐",
    title: "网络搜索助手",
    desc: "检索互联网公开信息，获取行业动态、市场趋势等外部知识",
    prompt:
      "调研 2025 年中国医药电商行业的发展现状与趋势，基于互联网公开信息，生成一份 Markdown 调研报告",
  },
  {
    icon: "🗄️",
    title: "数据库查询助手",
    desc: "查询企业 MySQL 业务库中的药品、库存与销售数据",
    prompt:
      "查询药品阿莫西林的库存与销售情况，分析销售趋势，并生成 Markdown 报告",
  },
  {
    icon: "📚",
    title: "RAGFlow 知识库助手",
    desc: "检索企业内部非结构化文档：制度文件、产品资料、研报等",
    prompt:
      "从企业内部知识库检索关于药品质量管理的相关资料，并汇总生成总结报告",
  },
  {
    icon: "📄",
    title: "报告生成",
    desc: "将调研结果整理为 Markdown / PDF 格式的交付文档",
    prompt:
      "综合调研结果，生成一份不少于 1000 字的 Markdown 调研报告，并转换为 PDF",
  },
];

/** 无消息时的引导视图：能力卡片，点击填入示例提示词 */
function WelcomeView({
  onPick,
}: {
  onPick: (prompt: string) => void;
}) {
  return (
    <div
      style={{
        flex: 1,
        overflowY: "auto",
        background: "#fff",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "56px 24px 24px",
      }}
    >
      <Typography.Title level={2} style={{ margin: 0 }}>
        深度研搜
      </Typography.Title>
      <Typography.Text type="secondary">
        对话式多智能体研究台
      </Typography.Text>
      <Typography.Paragraph
        type="secondary"
        style={{ marginTop: 12, marginBottom: 24, textAlign: "center" }}
      >
        点击下方卡片将示例提示词填入输入栏，或直接输入你的调研问题
      </Typography.Paragraph>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
          gap: 16,
          maxWidth: 1000,
          width: "100%",
        }}
      >
        {CAPABILITY_CARDS.map((c) => (
          <Card
            key={c.title}
            hoverable
            onClick={() => {
              onPick(c.prompt);
            }}
            styles={{ body: { padding: 16, height: "100%" } }}
            style={{ height: "100%" }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                marginBottom: 6,
              }}
            >
              <span style={{ fontSize: 22 }}>{c.icon}</span>
              <Typography.Text strong style={{ fontSize: 15 }}>
                {c.title}
              </Typography.Text>
            </div>
            <Typography.Text
              type="secondary"
              style={{ fontSize: 13, display: "block", marginBottom: 10 }}
            >
              {c.desc}
            </Typography.Text>
            <div
              style={{
                background: "#fafafa",
                border: "1px solid #f0f0f0",
                borderRadius: 8,
                padding: "8px 10px",
                minHeight: 60,
              }}
            >
              <Typography.Paragraph
                ellipsis={{ rows: 3 }}
                style={{
                  fontSize: 12,
                  color: "rgba(0,0,0,0.75)",
                  marginBottom: 0,
                  lineHeight: 1.6,
                }}
              >
                “{c.prompt}”
              </Typography.Paragraph>
            </div>
            <div
              style={{
                marginTop: 10,
                fontSize: 12,
                color: "#1677ff",
                textAlign: "right",
              }}
            >
              点击填入输入栏 →
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

/**
 * 对话主页面：
 * - /chat           新会话模式（无 threadId）
 * - /chat/:threadId 已有会话（恢复历史消息 + 实时进度 + 产物文件）
 */
export default function ChatPage() {
  const { threadId } = useParams<{ threadId: string }>();
  const navigate = useNavigate();
  const { message: antdMessage } = App.useApp();
  const inputRef = useRef<ChatInputHandle>(null);

  const session = useSessionStore((s) =>
    threadId ? s.sessions.find((x) => x.threadId === threadId) : undefined
  );
  const run = useTaskStore((s) =>
    threadId ? s.runs[threadId] : undefined
  );
  const taskStatus = run?.status ?? "idle";
  const socketStatus = run?.socketStatus ?? "idle";

  // 当前会话的实时连接（新会话模式在首次发送时由 useTaskRunner 建立）
  useSessionSocket(threadId);

  // 无效会话（已删除等）→ 回到新建页
  useEffect(() => {
    if (threadId && !session) navigate("/chat", { replace: true });
  }, [threadId, session, navigate]);

  // 页面重载后残留 running 会话：任务状态机为 idle，重置空闲计时起点
  useEffect(() => {
    if (!threadId) return;
    const st = useTaskStore.getState();
    if (session?.status === "running" && st.getRun(threadId).status === "idle") {
      st.touchEvent(threadId);
    }
  }, [threadId, session?.status]);

  const refreshFiles = useCallback(async () => {
    if (!threadId) return;
    const s = useSessionStore.getState().getSession(threadId);
    if (!s?.sessionDir) return;
    try {
      const files = await listFiles(s.sessionDir);
      useSessionStore.getState().updateLastAssistantFiles(threadId, files);
    } catch {
      // 静默：下次轮询/手动刷新重试
    }
  }, [threadId]);

  // sessionDir 出现或变化 → 立即拉取一次产物
  useEffect(() => {
    if (threadId && session?.sessionDir) void refreshFiles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [threadId, session?.sessionDir]);

  // 运行中每 10s 轮询产物（可看到工具中途生成的中间文件）
  useEffect(() => {
    if (!threadId) return;
    const t = window.setInterval(() => {
      const run = useTaskStore.getState().getRun(threadId);
      if (run.status === "running") void refreshFiles();
    }, 10_000);
    return () => window.clearInterval(t);
  }, [threadId, refreshFiles]);

  // 无事件空闲超过阈值 → 推断任务完成（后端没有显式完成事件）
  useEffect(() => {
    if (!threadId) return;
    const t = window.setInterval(() => {
      const st = useTaskStore.getState();
      const run = st.getRun(threadId);
      if (
        run.status === "running" &&
        run.lastEventAt &&
        Date.now() - run.lastEventAt > IDLE_DONE_MS
      ) {
        st.markDone(threadId);
        useSessionStore.getState().updateSession(threadId, { status: "done" });
        void refreshFiles();
      }
    }, 10_000);
    return () => window.clearInterval(t);
  }, [threadId, refreshFiles]);

  const messages = session?.messages ?? [];

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh" }}>
      <header
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "12px 24px",
          borderBottom: "1px solid #f0f0f0",
          background: "#fff",
        }}
      >
        <Space size={8}>
          <Typography.Title level={5} style={{ margin: 0, maxWidth: 360 }} ellipsis>
            {session?.title ?? "新调研"}
          </Typography.Title>
          {taskStatus === "running" || (session?.status === "running" && taskStatus === "idle") ? (
            <Tag color="processing">运行中</Tag>
          ) : null}
          {taskStatus === "cancelling" ? <Tag color="warning">取消中</Tag> : null}
          {session?.status === "done" ? <Tag color="success">已完成</Tag> : null}
          {session?.status === "cancelled" ? <Tag>已取消</Tag> : null}
          {session?.status === "error" ? <Tag color="error">出错</Tag> : null}
          {socketStatus === "reconnecting" ? <Tag color="warning">连接重连中</Tag> : null}
        </Space>

        <Space>
          <Button
            size="small"
            icon={<ReloadOutlined />}
            onClick={() => {
              void refreshFiles();
              antdMessage.success("已刷新产物文件");
            }}
          >
            刷新文件
          </Button>
        </Space>
      </header>

      {messages.length === 0 ? (
        <WelcomeView
          onPick={(prompt) => {
            useUiStore.getState().setInputDraft(prompt);
            inputRef.current?.focus();
          }}
        />
      ) : (
        <MessageList messages={messages} />
      )}

      <ChatInput ref={inputRef} threadId={threadId} />
    </div>
  );
}
