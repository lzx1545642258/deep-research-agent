import type { ReactNode } from "react";
import { Collapse, Spin } from "antd";
import {
  CloseCircleOutlined,
  FolderOpenOutlined,
  InfoCircleOutlined,
  MessageOutlined,
  RobotOutlined,
  StopOutlined,
  ToolOutlined,
} from "@ant-design/icons";
import type { MonitorEvent } from "../../api/types";
import { formatTime, summarizeArgs } from "../../utils/format";

const EVENT_META: Record<string, { icon: ReactNode; color: string }> = {
  session_created: { icon: <FolderOpenOutlined />, color: "#722ed1" },
  assistant_call: { icon: <RobotOutlined />, color: "#1677ff" },
  tool_start: { icon: <ToolOutlined />, color: "#fa8c16" },
  task_result: { icon: <MessageOutlined />, color: "#52c41a" },
  task_cancelled: { icon: <StopOutlined />, color: "#8c8c8c" },
  error: { icon: <CloseCircleOutlined />, color: "#ff4d4f" },
};

const FALLBACK_META = { icon: <InfoCircleOutlined />, color: "#8c8c8c" };

function EventItem({ ev }: { ev: MonitorEvent }) {
  const meta = EVENT_META[ev.event] ?? FALLBACK_META;
  const extra =
    ev.event === "assistant_call"
      ? (ev.data.args as { description?: string } | undefined)?.description
      : summarizeArgs(ev.data);

  return (
    <div style={{ display: "flex", gap: 8, padding: "4px 0" }}>
      <span style={{ color: meta.color, fontSize: 13, lineHeight: "20px" }}>
        {meta.icon}
      </span>
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ fontSize: 13, lineHeight: "20px" }}>{ev.message}</div>
        {extra ? (
          <div
            style={{
              fontSize: 12,
              color: "rgba(0,0,0,0.45)",
              wordBreak: "break-all",
              lineHeight: "18px",
              marginTop: 2,
            }}
          >
            {extra}
          </div>
        ) : null}
      </div>
      <span
        style={{
          fontSize: 12,
          color: "rgba(0,0,0,0.35)",
          whiteSpace: "nowrap",
          lineHeight: "20px",
        }}
      >
        {formatTime(ev.timestamp)}
      </span>
    </div>
  );
}

/**
 * 研究过程折叠面板：按时间线展示子智能体调用、工具执行、模型输出等事件。
 */
export default function ProgressPanel({
  events,
  running,
}: {
  events: MonitorEvent[];
  running: boolean;
}) {
  if (events.length === 0) return null;

  return (
    <Collapse
      ghost
      size="small"
      defaultActiveKey={["progress"]}
      items={[
        {
          key: "progress",
          label: (
            <span style={{ fontSize: 13, color: "rgba(0,0,0,0.65)" }}>
              研究过程（{events.length} 步）
              {running && (
                <Spin size="small" style={{ marginLeft: 8 }} />
              )}
            </span>
          ),
          children: (
            <div
              style={{
                maxHeight: 320,
                overflowY: "auto",
                padding: "4px 0",
              }}
            >
              {events.map((ev, i) => (
                <EventItem key={i} ev={ev} />
              ))}
            </div>
          ),
        },
      ]}
    />
  );
}
