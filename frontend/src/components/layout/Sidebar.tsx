import { Badge, Button, Empty, Layout, Popconfirm, Tooltip, Typography } from "antd";
import { DeleteOutlined, PlusOutlined } from "@ant-design/icons";
import { useLocation, useNavigate } from "react-router-dom";
import { useSessionStore, type SessionStatus } from "../../stores/sessionStore";
import { formatSessionTime } from "../../utils/format";

const STATUS_META: Record<SessionStatus, { status: "processing" | "success" | "error" | "default"; label: string }> = {
  running: { status: "processing", label: "运行中" },
  done: { status: "success", label: "已完成" },
  cancelled: { status: "default", label: "已取消" },
  error: { status: "error", label: "出错" },
  idle: { status: "default", label: "空闲" },
};

/** 左侧会话栏：新建会话、会话列表（状态徽标 + 删除） */
export default function Sidebar() {
  const sessions = useSessionStore((s) => s.sessions);
  const deleteSession = useSessionStore((s) => s.deleteSession);
  const navigate = useNavigate();
  const location = useLocation();

  const current = location.pathname.startsWith("/chat/")
    ? location.pathname.split("/")[2]
    : null;

  return (
    <Layout.Sider
      width={260}
      theme="light"
      style={{ borderRight: "1px solid #f0f0f0", height: "100vh" }}
    >
      <div
        style={{
          padding: "16px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 8,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title level={5} style={{ margin: 0, whiteSpace: "nowrap" }}>
            深度研搜
          </Typography.Title>
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            对话式多智能体研究台
          </Typography.Text>
        </div>
        <Button
          type="primary"
          size="small"
          icon={<PlusOutlined />}
          onClick={() => navigate("/chat")}
        >
          新建
        </Button>
      </div>

      <div style={{ overflowY: "auto", height: "calc(100vh - 70px)" }}>
        {sessions.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="暂无会话"
            style={{ marginTop: 48 }}
          />
        ) : (
          sessions.map((s) => {
            const active = current === s.threadId;
            const meta = STATUS_META[s.status];
            return (
              <div
                key={s.threadId}
                onClick={() => navigate(`/chat/${s.threadId}`)}
                style={{
                  cursor: "pointer",
                  padding: "10px 12px 10px 16px",
                  background: active ? "#e6f4ff" : undefined,
                  borderLeft: active ? "3px solid #1677ff" : "3px solid transparent",
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                }}
              >
                <Tooltip title={meta.label}>
                  <Badge status={meta.status} />
                </Tooltip>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <Typography.Text
                    ellipsis
                    strong={active}
                    style={{ display: "block", fontSize: 13 }}
                  >
                    {s.title}
                  </Typography.Text>
                  <Typography.Text
                    type="secondary"
                    style={{ fontSize: 12 }}
                  >
                    {formatSessionTime(s.lastActiveAt)}
                  </Typography.Text>
                </div>
                <Popconfirm
                  title="删除该会话？"
                  description="仅删除本地记录，后端产物目录仍保留。"
                  okText="删除"
                  cancelText="取消"
                  onConfirm={(e) => {
                    e?.stopPropagation();
                    deleteSession(s.threadId);
                    if (active) navigate("/chat");
                  }}
                  onCancel={(e) => e?.stopPropagation()}
                >
                  <Button
                    type="text"
                    size="small"
                    icon={<DeleteOutlined />}
                    onClick={(e) => e.stopPropagation()}
                  />
                </Popconfirm>
              </div>
            );
          })
        )}
      </div>
    </Layout.Sider>
  );
}
