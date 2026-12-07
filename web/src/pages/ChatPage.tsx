import * as React from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { Download, FileText, Sparkles } from "lucide-react";
import { chatApi, conversationsApi, libraryApi } from "@/lib/api";
import type { AgentMode, ChatMessage as Msg } from "@/lib/types";
import { cn, downloadText, uid } from "@/lib/utils";
import { useChatEngine } from "@/hooks/useChatEngine";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { ChatMessage } from "@/components/chat/ChatMessage";
import { ChatInput } from "@/components/chat/ChatInput";
import { SelectionToolbar } from "@/components/chat/SelectionToolbar";
import { AgentBadge } from "@/components/chat/AgentBadge";
import { Button } from "@/components/ui/button";
import { SkeletonLines } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";

const SUGGESTIONS = [
  { icon: "🔭", title: "Deep research", prompt: "Perform deep research on the latest advances in Agentic RAG with hierarchical verification." },
  { icon: "🔬", title: "Analyze a paper", prompt: "Provide a structured Paper Analysis of the 'Attention Is All You Need' transformer architecture." },
  { icon: "💻", title: "Write code", prompt: "Write a Python function to merge overlapping intervals, with tests and complexity analysis." },
  { icon: "🌐", title: "Latest AI news", prompt: "What are the most important AI breakthroughs and product launches this week?" },
];

const AGENT_MODES: { id: AgentMode; label: string }[] = [
  { id: "auto", label: "✨ Auto" },
  { id: "general", label: "💬 General" },
  { id: "research", label: "🔍 Research" },
  { id: "rag", label: "📄 Docs" },
  { id: "coding", label: "💻 Coding" },
];

export default function ChatPage() {
  const { threadId: paramId } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { toast } = useUI();
  const { openDoubt, setPageContext } = useFloatingChat();
  const [threadId, setThreadId] = React.useState<string | null>(paramId || null);
  const [agentMode, setAgentMode] = React.useState<AgentMode>("auto");
  const scrollRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    setThreadId(paramId || null);
  }, [paramId]);

  const engine = useChatEngine(threadId, (id) => navigate(`/chat/${id}`, { replace: true }));
  const { messages, streaming, agent, tools, activitySteps, loading } = engine;

  React.useEffect(() => {
    const lastAssistant = [...messages].reverse().find((m) => m.role === "assistant" && m.content);
    setPageContext({
      pageId: "chat",
      pageTitle: "Main AI Chat",
      itemTitle: threadId ? "Active Conversation" : "New Conversation",
      itemType: "conversation",
      itemContent: lastAssistant?.content?.slice(0, 2000) || "",
    });
  }, [threadId, messages, setPageContext]);

  // Auto-send a prompt passed via ?prompt= from the home search bar.
  const autoSent = React.useRef(false);
  React.useEffect(() => {
    const p = searchParams.get("prompt");
    if (p && !autoSent.current) {
      autoSent.current = true;
      setSearchParams({}, { replace: true });
      void engine.send(p);
    }
  }, [searchParams, setSearchParams, engine]);

  React.useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: streaming ? "auto" : "smooth" });
  }, [messages, streaming]);

  const onFeedback = async (index: number, value: "like" | "dislike") => {
    if (!threadId) return;
    const current = messages[index]?.feedback;
    const next = current === value ? "none" : value;
    engine.setMessages((prev) => prev.map((m, i) => (i === index ? { ...m, feedback: next === "none" ? null : (next as any) } : m)));
    try {
      await chatApi.feedback(threadId, index, next as any);
    } catch {
      toast({ title: "Could not save feedback", variant: "error" });
    }
  };

  const onEdit = (userIndex: number, text: string) => {
    const target = rendered.find((r) => r.userIndex === userIndex);
    if (!target) return;
    engine.setMessages((prev) => [...prev.slice(0, target.fullIndex), { id: uid("u"), role: "user", content: text }]);
    void engine.edit(userIndex, text);
  };

  const onExport = async (fmt: "md" | "txt") => {
    if (!threadId) return;
    try {
      const res = await conversationsApi.export(threadId, fmt);
      downloadText(res.filename, res.content, res.media_type);
      toast({ title: "Conversation exported", variant: "success" });
    } catch {
      toast({ title: "Export failed", variant: "error" });
    }
  };

  const onUpload = async (file: File, onProgress: (pct: number) => void) => {
    const id = await engine.ensureThread();
    const res = await libraryApi.uploadWithProgress(file, id, onProgress);
    if (res.ok) {
      const chunks = res.meta?.chunks ?? 0;
      toast({ title: "File indexed", description: `${file.name} · ${chunks} chunks`, variant: "success" });
    } else {
      toast({ title: "Upload failed", description: res.error || file.name, variant: "error" });
    }
    return { ok: res.ok, error: res.error };
  };

  // Pre-compute indices.
  let ui = -1;
  let lastUser = "";
  const rendered = messages.map((m, i) => {
    if (m.role === "user") {
      ui++;
      lastUser = m.content;
      return { m, fullIndex: i, userIndex: ui, assistantIndex: -1, originalPrompt: "" };
    }
    return { m, fullIndex: i, userIndex: -1, assistantIndex: i, originalPrompt: lastUser };
  });
  const enriched = rendered.map((r) => ({ ...r.m, assistantIndex: r.assistantIndex, originalPrompt: r.originalPrompt }));

  const lastAssistantId = [...messages].reverse().find((m) => m.role === "assistant")?.id;
  const showEmpty = !loading && messages.length === 0;

  return (
    <div className="grid grid-cols-1 gap-4">
      {/* Use min-h-0 + flex-col so inner flex children shrink/scroll correctly */}
      <div className="flex flex-col" style={{ height: "calc(100dvh - 7.5rem)" }}>
        {/* Scroll area */}
        <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto pr-1">
          <SelectionToolbar containerRef={scrollRef} sourceTitle="AI Chat Conversation" />
          {loading ? (
            <div className="mx-auto max-w-3xl space-y-4 py-6">
              <SkeletonLines count={5} />
            </div>
          ) : showEmpty ? (
            <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center text-center">
              <motion.div initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-brand-gradient text-2xl text-white shadow-accent">
                ✦
              </motion.div>
              <h2 className="text-2xl font-bold">How can I help your research today?</h2>
              <p className="mt-1 text-sm text-muted-foreground">Routes to a specialist agent — web research, documents, coding, or general chat.</p>
              <div className="mt-6 grid w-full gap-3 sm:grid-cols-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s.title}
                    onClick={() => engine.send(s.prompt, agentMode)}
                    className="rounded-xl border bg-card/70 p-4 text-left transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-card"
                  >
                    <div className="mb-1 text-xl">{s.icon}</div>
                    <p className="text-sm font-semibold">{s.title}</p>
                    <p className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">{s.prompt}</p>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5 py-4">
              {enriched.map((m, i) => {
                const r = rendered[i];
                return (
                  <ChatMessage
                    key={m.id}
                    message={m}
                    userIndex={r.userIndex}
                    assistantIndex={r.assistantIndex}
                    isLastAssistant={m.id === lastAssistantId}
                    streaming={streaming}
                    onEdit={(uIdx, text) => {
                      const target = rendered.find((x) => x.userIndex === uIdx);
                      if (!target) return;
                      engine.setMessages((prev) => [...prev.slice(0, target.fullIndex), { id: uid("u"), role: "user", content: text }]);
                      void engine.edit(uIdx, text, agentMode);
                    }}
                    onRegenerate={() => engine.regenerate(agentMode)}
                    onFeedback={onFeedback}
                    onAskDoubt={(msg) => {
                      const tid = threadId || "temp";
                      openDoubt({
                        threadId: tid,
                        messageIndex: msg.assistantIndex ?? i,
                        originalPrompt: msg.originalPrompt || "",
                        originalResponse: msg.content,
                        title: `Doubt on: ${(msg.originalPrompt || msg.content).slice(0, 42)}…`,
                      });
                    }}
                  />
                );
              })}
            </div>
          )}
        </div>

        {/* Status + mode pills + input */}
        <div className="mx-auto w-full max-w-3xl pt-2">
          {streaming && (
            <div className="mb-2 flex flex-wrap items-center gap-2 px-1">
              <AgentBadge agent={agent} />
              {activitySteps.length > 0 && (
                <span className="text-xs text-muted-foreground">
                  {activitySteps[activitySteps.length - 1].label}
                </span>
              )}
              {tools.slice(-3).map((t, i) => (
                <span
                  key={i}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs",
                    t.status === "error" ? "bg-destructive/15 text-destructive" : t.status === "done" ? "bg-success/15 text-success" : "bg-primary-soft text-primary",
                  )}
                >
                  {t.label}
                  {t.status === "running" && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-current" />}
                </span>
              ))}
            </div>
          )}
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2 px-1">
            <div className="flex flex-wrap items-center gap-1">
              {AGENT_MODES.map((m) => (
                <button
                  key={m.id}
                  onClick={() => setAgentMode(m.id)}
                  className={cn(
                    "rounded-full px-2.5 py-0.5 text-[11px] font-medium transition-colors",
                    agentMode === m.id
                      ? "bg-primary text-primary-foreground shadow-xs"
                      : "bg-muted/70 text-muted-foreground hover:text-foreground",
                  )}
                >
                  {m.label}
                </button>
              ))}
            </div>
            {threadId && messages.length > 0 && (
              <div className="flex gap-1">
                <Button variant="ghost" size="sm" onClick={() => onExport("md")}>
                  <Download className="h-3.5 w-3.5" /> .MD
                </Button>
                <Button variant="ghost" size="sm" onClick={() => onExport("txt")}>
                  <FileText className="h-3.5 w-3.5" /> .TXT
                </Button>
              </div>
            )}
          </div>
          <ChatInput onSend={(text) => engine.send(text, agentMode)} onStop={engine.stop} streaming={streaming} onUpload={onUpload} />
        </div>
      </div>
    </div>
  );
}