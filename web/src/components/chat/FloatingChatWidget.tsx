import * as React from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  FileText,
  HelpCircle,
  Loader2,
  Maximize2,
  MessageCircle,
  Minimize2,
  Paperclip,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { doubtApi, libraryApi } from "@/lib/api";
import type { DoubtMessage } from "@/lib/types";
import { cn, uid } from "@/lib/utils";
import { useFloatingChat } from "@/store/floatingChat";
import { useUI } from "@/store/ui";
import { Markdown } from "@/components/common/Markdown";
import { Button } from "@/components/ui/button";

interface AttachedFile {
  id: string;
  name: string;
  status: "uploading" | "done" | "error";
  progress: number;
}

export function FloatingChatWidget() {
  const { open, minimized, mode, pageContext, doubtTarget, toggleOpen, setMinimized, close, openContextual } =
    useFloatingChat();
  const { toast } = useUI();

  const [contextualMessages, setContextualMessages] = React.useState<DoubtMessage[]>([]);
  const [doubtMessages, setDoubtMessages] = React.useState<DoubtMessage[]>([]);
  const [input, setInput] = React.useState("");
  const [streaming, setStreaming] = React.useState(false);
  const [attachments, setAttachments] = React.useState<AttachedFile[]>([]);
  const floatThreadRef = React.useRef<string>(uid("float"));
  const fileRef = React.useRef<HTMLInputElement>(null);
  const scrollRef = React.useRef<HTMLDivElement>(null);

  // Load persisted doubt thread when opening Ask Doubt on a specific message
  React.useEffect(() => {
    if (mode === "doubt" && doubtTarget) {
      doubtApi
        .get(doubtTarget.threadId, doubtTarget.messageIndex)
        .then((r) => setDoubtMessages(r.messages || []))
        .catch(() => setDoubtMessages([]));
    }
  }, [mode, doubtTarget?.threadId, doubtTarget?.messageIndex]);

  const activeMessages = mode === "doubt" && doubtTarget ? doubtMessages : contextualMessages;

  React.useEffect(() => {
    if (open && !minimized) {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
    }
  }, [activeMessages, open, minimized]);

  const onFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    if (!files.length) return;
    for (const file of files) {
      const id = uid("att");
      setAttachments((prev) => [...prev, { id, name: file.name, status: "uploading", progress: 0 }]);
      const res = await libraryApi.uploadWithProgress(file, floatThreadRef.current, (pct) => {
        setAttachments((prev) => prev.map((a) => (a.id === id ? { ...a, progress: pct } : a)));
      });
      if (res.ok) {
        setAttachments((prev) => prev.map((a) => (a.id === id ? { ...a, status: "done", progress: 100 } : a)));
        toast({ title: "Attached to floating chat", description: file.name, variant: "success" });
      } else {
        setAttachments((prev) => prev.map((a) => (a.id === id ? { ...a, status: "error" } : a)));
        toast({ title: "Upload failed", description: res.error || file.name, variant: "error" });
      }
    }
  };

  const clearConversation = async () => {
    if (streaming) return;
    if (mode === "doubt" && doubtTarget) {
      try {
        await doubtApi.clear(doubtTarget.threadId, doubtTarget.messageIndex);
      } catch {
        /* ignore */
      }
      setDoubtMessages([]);
    } else {
      setContextualMessages([]);
      setAttachments([]);
      floatThreadRef.current = uid("float");
    }
  };

  const send = async (override?: string) => {
    const q = (override ?? input).trim();
    if (!q || streaming) return;
    if (!override) setInput("");

    const setMsgs = mode === "doubt" && doubtTarget ? setDoubtMessages : setContextualMessages;
    setMsgs((prev) => [...prev, { role: "user", content: q }, { role: "assistant", content: "" }]);
    setStreaming(true);

    try {
      const stream =
        mode === "doubt" && doubtTarget
          ? doubtApi.answer({
              thread_id: doubtTarget.threadId,
              message_index: doubtTarget.messageIndex,
              original_prompt: doubtTarget.originalPrompt,
              original_response: doubtTarget.originalResponse,
              query: q,
            })
          : doubtApi.contextual({
              query: q,
              page_id: pageContext?.pageId || "home",
              page_title: pageContext?.pageTitle || "Home",
              item_title: pageContext?.itemTitle || "",
              item_type: pageContext?.itemType || "",
              item_content: pageContext?.itemContent || "",
              item_url: pageContext?.itemUrl || "",
              float_thread_id: attachments.some((a) => a.status === "done") ? floatThreadRef.current : "",
              history: contextualMessages.slice(-8).map((m) => ({ role: m.role, content: m.content })),
            });

      for await (const ev of stream) {
        if (ev.type === "token") {
          setMsgs((prev) => {
            const copy = [...prev];
            const last = copy[copy.length - 1];
            if (last?.role === "assistant") copy[copy.length - 1] = { ...last, content: last.content + ev.content };
            return copy;
          });
        }
      }
    } catch (err) {
      setMsgs((prev) => {
        const copy = [...prev];
        const last = copy[copy.length - 1];
        if (last?.role === "assistant") {
          copy[copy.length - 1] = { ...last, content: `⚠️ ${String(err)}` };
        }
        return copy;
      });
    } finally {
      setStreaming(false);
    }
  };

  const contextLabel =
    mode === "doubt" && doubtTarget
      ? doubtTarget.title || "Ask Doubt (Preserves Original Answer)"
      : pageContext?.itemTitle
        ? `${pageContext.pageTitle} · ${pageContext.itemTitle}`
        : pageContext?.pageTitle || "Page Assistant";

  const quickPrompts =
    mode === "doubt"
      ? ["Explain this more simply", "Give a concrete example", "Why does this matter?"]
      : pageContext?.itemTitle
        ? ["Explain this in simple terms", "Summarize key takeaways", "What are the limitations?"]
        : ["What can I do on this page?", "Summarize my uploaded file"];

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-3">
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 18, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 14, scale: 0.96 }}
            transition={{ duration: 0.2, ease: [0.16, 1, 0.3, 1] }}
            className={cn(
              "flex w-[calc(100vw-2.5rem)] flex-col overflow-hidden rounded-2xl border bg-card/95 shadow-composer backdrop-blur-xl sm:w-[390px]",
              minimized ? "h-auto" : "h-[520px] max-h-[calc(100dvh-6.5rem)]",
            )}
          >
            {/* Header */}
            <div className="flex items-center gap-2 border-b bg-primary-soft/60 px-3.5 py-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-brand-gradient text-white shadow-accent">
                {mode === "doubt" ? <HelpCircle className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <p className="truncate text-sm font-semibold">
                    {mode === "doubt" ? "Contextual Doubt" : "AI Assistant"}
                  </p>
                  {mode === "doubt" && (
                    <button
                      onClick={openContextual}
                      className="rounded-full bg-background/80 px-2 py-0.5 text-[10px] font-medium text-primary hover:bg-background"
                      title="Switch to Page Assistant"
                    >
                      Page Chat
                    </button>
                  )}
                </div>
                <p className="truncate text-[11px] text-muted-foreground" title={contextLabel}>
                  {contextLabel}
                </p>
              </div>
              <div className="flex items-center gap-0.5">
                {activeMessages.length > 0 && (
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-muted-foreground hover:text-destructive"
                    onClick={clearConversation}
                    title="Clear conversation"
                    aria-label="Clear floating conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-muted-foreground"
                  onClick={() => setMinimized(!minimized)}
                  title={minimized ? "Expand" : "Minimize"}
                  aria-label={minimized ? "Expand floating chat" : "Minimize floating chat"}
                >
                  {minimized ? <Maximize2 className="h-3.5 w-3.5" /> : <Minimize2 className="h-3.5 w-3.5" />}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-muted-foreground"
                  onClick={close}
                  title="Close"
                  aria-label="Close floating chat"
                >
                  <X className="h-4 w-4" />
                </Button>
              </div>
            </div>

            {!minimized && (
              <>
                {/* Messages */}
                <div ref={scrollRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3.5">
                  {mode === "doubt" && doubtTarget && (
                    <div className="rounded-xl border border-primary/20 bg-primary-soft/40 p-2.5 text-xs">
                      <p className="font-semibold text-primary">Clarifying original response</p>
                      <p className="mt-0.5 line-clamp-2 text-muted-foreground">{doubtTarget.originalResponse}</p>
                    </div>
                  )}

                  {activeMessages.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center py-6 text-center">
                      <p className="text-sm font-medium">
                        {mode === "doubt" ? "Ask a follow-up doubt" : "Ask about this page or attach a file"}
                      </p>
                      <p className="mt-1 max-w-[260px] text-xs text-muted-foreground">
                        {mode === "doubt"
                          ? "Your original answer stays untouched while you explore details here."
                          : "Separate from your main chat — stays open as you browse workspaces."}
                      </p>
                      <div className="mt-4 flex flex-wrap justify-center gap-1.5">
                        {quickPrompts.map((p) => (
                          <button
                            key={p}
                            onClick={() => void send(p)}
                            className="rounded-full border bg-background/80 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-primary"
                          >
                            {p}
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    activeMessages.map((m, i) => (
                      <div key={i} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
                        <div
                          className={cn(
                            "max-w-[88%] rounded-2xl px-3 py-2 text-xs",
                            m.role === "user"
                              ? "rounded-br-sm bg-brand-gradient text-primary-foreground shadow-sm"
                              : "rounded-bl-sm border bg-background/80 text-foreground",
                          )}
                        >
                          {m.role === "user" ? (
                            <p className="whitespace-pre-wrap break-words">{m.content}</p>
                          ) : m.content ? (
                            <Markdown content={m.content} className="prose-chat text-xs" />
                          ) : (
                            <span className="inline-flex items-center gap-1.5 text-muted-foreground">
                              <Loader2 className="h-3 w-3 animate-spin" /> Thinking…
                            </span>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>

                {/* Attachments */}
                {attachments.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 border-t bg-muted/30 px-3 py-1.5">
                    {attachments.map((a) => (
                      <span
                        key={a.id}
                        className="inline-flex items-center gap-1 rounded-full border bg-background px-2 py-0.5 text-[11px]"
                      >
                        <FileText className="h-3 w-3 text-primary" />
                        <span className="max-w-[110px] truncate">{a.name}</span>
                        {a.status === "uploading" && <span className="text-primary">{a.progress}%</span>}
                        <button
                          onClick={() => setAttachments((prev) => prev.filter((x) => x.id !== a.id))}
                          className="text-muted-foreground hover:text-foreground"
                          aria-label="Remove attachment"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                )}

                {/* Input */}
                <div className="border-t bg-background/60 p-2.5">
                  <div className="flex items-end gap-1.5 rounded-xl border bg-background px-2 py-1.5 focus-within:ring-2 focus-within:ring-ring">
                    <input
                      ref={fileRef}
                      type="file"
                      multiple
                      accept=".pdf,.docx,.txt,.md,.markdown,.csv,.xlsx,.pptx,.png,.jpg,.jpeg,.webp,.json,.py,.ipynb"
                      className="hidden"
                      onChange={onFileSelect}
                    />
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 shrink-0 text-muted-foreground hover:text-primary"
                      onClick={() => fileRef.current?.click()}
                      title="Attach files or images"
                      aria-label="Attach files to floating chat"
                    >
                      <Paperclip className="h-4 w-4" />
                    </Button>
                    <textarea
                      rows={1}
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          void send();
                        }
                      }}
                      placeholder={mode === "doubt" ? "Ask a follow-up doubt…" : "Ask about this page…"}
                      className="max-h-24 flex-1 resize-none bg-transparent py-1 text-xs outline-none placeholder:text-muted-foreground"
                    />
                    <Button
                      size="icon"
                      className="h-7 w-7 shrink-0"
                      onClick={() => void send()}
                      disabled={streaming || !input.trim()}
                      aria-label="Send floating message"
                    >
                      <Send className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Fixed Bottom-Right Launcher Button */}
      <motion.button
        whileHover={{ scale: 1.06 }}
        whileTap={{ scale: 0.95 }}
        onClick={toggleOpen}
        aria-label="Toggle Floating AI Assistant"
        title="Floating Contextual AI Assistant"
        className="group relative flex h-13 w-13 items-center justify-center rounded-full bg-brand-gradient p-3.5 text-white shadow-accent ring-2 ring-background transition-shadow hover:shadow-lg"
      >
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-5 w-5" />}
        {!open && (pageContext?.itemTitle || mode === "doubt") && (
          <span className="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full border-2 border-background bg-emerald-400" />
        )}
      </motion.button>
    </div>
  );
}
