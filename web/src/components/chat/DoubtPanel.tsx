import * as React from "react";
import { motion } from "framer-motion";
import { ArrowUp, MessageCircleQuestion, Trash2, X } from "lucide-react";
import { doubtApi } from "@/lib/api";
import type { ChatMessage, DoubtMessage } from "@/lib/types";
import { uid } from "@/lib/utils";
import { Markdown } from "@/components/common/Markdown";
import { Button } from "@/components/ui/button";
import { ThinkingDots } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

export function DoubtPanel({
  threadId,
  anchor,
  onClose,
}: {
  threadId: string;
  anchor: ChatMessage;
  onClose: () => void;
}) {
  const messageIndex = anchor.assistantIndex ?? 0;
  const [messages, setMessages] = React.useState<DoubtMessage[]>([]);
  const [input, setInput] = React.useState("");
  const [streaming, setStreaming] = React.useState(false);
  const scrollRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    let active = true;
    doubtApi
      .get(threadId, messageIndex)
      .then((res) => active && setMessages(res.messages))
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [threadId, messageIndex]);

  React.useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, streaming]);

  const send = async () => {
    const q = input.trim();
    if (!q || streaming) return;
    setInput("");
    setStreaming(true);
    setMessages((prev) => [...prev, { role: "user", content: q }]);
    let acc = "";
    try {
      for await (const ev of doubtApi.answer({
        thread_id: threadId,
        message_index: messageIndex,
        original_prompt: anchor.originalPrompt || "",
        original_response: anchor.content,
        query: q,
      })) {
        if (ev.type === "token") {
          acc += (ev as any).content;
          setMessages((prev) => {
            const last = prev[prev.length - 1];
            if (last?.role === "assistant") return [...prev.slice(0, -1), { ...last, content: acc }];
            return [...prev, { role: "assistant", content: acc }];
          });
        }
      }
      if (acc) {
        setMessages((prev) => {
          const last = prev[prev.length - 1];
          if (last?.role === "assistant") return [...prev.slice(0, -1), { ...last, content: acc }];
          return [...prev, { role: "assistant", content: acc }];
        });
      }
    } finally {
      setStreaming(false);
    }
  };

  const clear = async () => {
    await doubtApi.clear(threadId, messageIndex);
    setMessages([]);
  };

  return (
    <motion.aside
      initial={{ opacity: 0, x: 24 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 24 }}
      transition={{ type: "spring", stiffness: 320, damping: 32 }}
      className="flex h-[calc(100vh-8rem)] flex-col rounded-2xl border border-doubt/30 bg-card/70 shadow-card backdrop-blur-xl"
    >
      <div className="flex items-center gap-2 border-b border-doubt/20 p-3">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-doubt/15 text-doubt">
          <MessageCircleQuestion className="h-4 w-4" />
        </div>
        <div className="flex-1">
          <p className="text-sm font-semibold">Contextual Doubt Window</p>
          <p className="text-[11px] text-muted-foreground">Clarify this response in isolation</p>
        </div>
        {messages.length > 0 && (
          <button onClick={clear} className="rounded-md p-1.5 text-muted-foreground hover:text-destructive" aria-label="Clear doubts">
            <Trash2 className="h-4 w-4" />
          </button>
        )}
        <button onClick={onClose} className="rounded-md p-1.5 text-muted-foreground hover:text-foreground" aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="border-b border-doubt/10 bg-doubt/5 p-3">
        <p className="line-clamp-2 text-xs text-muted-foreground">
          <span className="font-semibold text-doubt">Regarding: </span>
          {anchor.content.slice(0, 180)}
        </p>
      </div>

      <div ref={scrollRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3">
        {messages.length === 0 && !streaming && (
          <div className="flex h-full flex-col items-center justify-center px-4 text-center">
            <MessageCircleQuestion className="mb-2 h-8 w-8 text-doubt/60" />
            <p className="text-sm text-muted-foreground">Ask a follow-up about this answer. Your main chat stays untouched.</p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div
              className={cn(
                "max-w-[90%] rounded-xl px-3 py-2 text-sm",
                m.role === "user" ? "bg-doubt/15 text-foreground" : "border bg-background/60",
              )}
            >
              {m.role === "assistant" ? <Markdown content={m.content} className="prose-chat text-sm" /> : <p className="whitespace-pre-wrap">{m.content}</p>}
            </div>
          </div>
        ))}
        {streaming && messages[messages.length - 1]?.role === "user" && <ThinkingDots label="Clarifying" />}
      </div>

      <div className="border-t p-2">
        <div className="flex items-end gap-1 rounded-xl border bg-background/60 p-1.5 focus-within:ring-2 focus-within:ring-doubt/40">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            rows={1}
            placeholder="Ask a doubt…"
            className="max-h-24 flex-1 resize-none bg-transparent px-2 py-1 text-sm outline-none placeholder:text-muted-foreground"
          />
          <Button size="icon" onClick={send} disabled={!input.trim() || streaming} aria-label="Send doubt" className="bg-doubt hover:bg-doubt/90">
            <ArrowUp className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </motion.aside>
  );
}