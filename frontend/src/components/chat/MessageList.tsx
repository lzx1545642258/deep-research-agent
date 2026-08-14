import { useEffect, useRef } from "react";
import type { ChatMessage } from "../../api/types";
import MessageItem from "./MessageItem";

/** 消息流：自动吸底 */
export default function MessageList({
  messages,
}: {
  messages: ChatMessage[];
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages]);

  return (
    <div
      ref={ref}
      style={{
        flex: 1,
        overflowY: "auto",
        padding: "16px 24px",
        background: "#fff",
      }}
    >
      {messages.map((m) => (
        <MessageItem key={m.id} message={m} />
      ))}
    </div>
  );
}
