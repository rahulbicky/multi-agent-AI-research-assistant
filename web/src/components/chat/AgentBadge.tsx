import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const MAP: Record<string, { label: string; icon: string; cls: string }> = {
  General: { label: "General", icon: "💬", cls: "bg-sky-500/15 text-sky-500" },
  Research: { label: "Research", icon: "🔍", cls: "bg-violet-500/15 text-violet-500" },
  RAG: { label: "Document", icon: "📄", cls: "bg-emerald-500/15 text-emerald-500" },
  Coding: { label: "Coding", icon: "💻", cls: "bg-amber-500/15 text-amber-500" },
};

export function AgentBadge({ agent, className }: { agent?: string | null; className?: string }) {
  if (!agent) return null;
  const m = MAP[agent] || { label: agent, icon: "✨", cls: "bg-primary-soft text-primary" };
  return (
    <Badge className={cn("border-transparent", m.cls, className)}>
      <span>{m.icon}</span>
      {m.label}
    </Badge>
  );
}