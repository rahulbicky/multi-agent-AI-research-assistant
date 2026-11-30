import * as React from "react";
import { motion } from "framer-motion";
import { Check, Copy, HelpCircle, Pencil, RefreshCw, ThumbsDown, ThumbsUp, X } from "lucide-react";
import type { ChatMessage as Msg } from "@/lib/types";
import { cn, copyToClipboard } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { Markdown } from "@/components/common/Markdown";
import { AgentBadge } from "./AgentBadge";
import { SourcesPanel } from "./SourcesPanel";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { ThinkingDots } from "@/components/ui/spinner";

interface Props {
  message: Msg;
  userIndex: number;
  isLastAssistant: boolean;
  streaming: boolean;
  onEdit: (userIndex: number, text: string) => void;
  onRegenerate: () => void;
  onFeedback: (index: number, value: "like" | "dislike") => void;
  onAskDoubt: (m: Msg) => void;
  assistantIndex: number;
}

export function ChatMessage({ message, userIndex, isLastAssistant, streaming, onEdit, onRegenerate, onFeedback, onAskDoubt, assistantIndex }: Props) {
  const { toast } = useUI();
  const [copied, setCopied] = React.useState(false);
  const [editing, setEditing] = React.useState(false);
  const [draft, setDraft] = React.useState(message.content);

  const isUser = message.role === "user";
  const waiting = !isUser && streaming && isLastAssistant && !message.content;

  const doCopy = async () => {
    if (await copyToClipboard(message.content)) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } else toast({ title: "Copy failed", variant: "error" });
  };

  if (isUser) {
    return (
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex justify-end">
        <div className="max-w-[85%]">
          {editing ? (
            <div className="rounded-2xl border bg-card p-2 shadow-sm">
              <Textarea value={draft} onChange={(e) => setDraft(e.target.value)} className="min-h-[60px]" autoFocus />
              <div className="mt-2 flex justify-end gap-2">
                <Button variant="ghost" size="sm" onClick={() => { setEditing(false); setDraft(message.content); }}>
                  <X className="h-4 w-4" /> Cancel
                </Button>
                <Button
                  size="sm"
                  onClick={() => {
                    onEdit(userIndex, draft.trim());
                    setEditing(false);
                  }}
                  disabled={!draft.trim()}
                >
                  <Check className="h-4 w-4" /> Save & Resend
                </Button>
              </div>
            </div>
          ) : (
            <div className="group relative">
              <div className="rounded-2xl rounded-br-md bg-brand-gradient px-4 py-2.5 text-sm text-primary-foreground shadow-accent">
                <p className="whitespace-pre-wrap break-words">{message.content}</p>
              </div>
              <button
                onClick={() => setEditing(true)}
                className="absolute -left-9 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-muted-foreground opacity-0 transition-opacity hover:text-foreground group-hover:opacity-100"
                aria-label="Edit message"
              >
                <Pencil className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </motion.div>
    );
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="flex gap-3">
      <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-gradient text-sm shadow-accent">
        ✦
      </div>
      <div className="min-w-0 flex-1">
        <div className="mb-1 flex items-center gap-2">
          <AgentBadge agent={message.agent_name} />
          {message.created_at && (
            <span className="text-[10px] text-muted-foreground">
              {new Date(message.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
            </span>
          )}
        </div>
        <div className={cn("rounded-2xl rounded-tl-md border bg-card/80 p-4 shadow-sm", message.error && "border-destructive/40")}>
          {waiting ? (
            <ThinkingDots />
          ) : (
            <Markdown content={message.content} className="prose-chat" />
          )}
          {message.sources && <SourcesPanel sources={message.sources} />}
        </div>

        {/* Actions */}
        {!waiting && message.content && (
          <div className="mt-1.5 flex flex-wrap items-center gap-1">
            <button onClick={doCopy} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground">
              {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied" : "Copy"}
            </button>
            {isLastAssistant && !streaming && (
              <button onClick={onRegenerate} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground">
                <RefreshCw className="h-3.5 w-3.5" /> Regenerate
              </button>
            )}
            <button
              onClick={() => onFeedback(assistantIndex, "like")}
              className={cn("rounded-md p-1.5 hover:bg-muted", message.feedback === "like" ? "text-success" : "text-muted-foreground hover:text-foreground")}
              aria-label="Good response"
            >
              <ThumbsUp className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={() => onFeedback(assistantIndex, "dislike")}
              className={cn("rounded-md p-1.5 hover:bg-muted", message.feedback === "dislike" ? "text-destructive" : "text-muted-foreground hover:text-foreground")}
              aria-label="Bad response"
            >
              <ThumbsDown className="h-3.5 w-3.5" />
            </button>
            <button onClick={() => onAskDoubt(message)} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground">
              <HelpCircle className="h-3.5 w-3.5" /> Ask Doubt
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
}