import { Bookmark, BookmarkCheck, ExternalLink, MessageSquare } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatRelative } from "@/lib/utils";
import { cn } from "@/lib/utils";

export function DiscoveryCard({
  title,
  meta,
  summary,
  url,
  category,
  date,
  saved,
  onSave,
  onDiscuss,
  footer,
}: {
  title: string;
  meta?: string;
  summary?: string;
  url: string;
  category?: string;
  date?: string;
  saved?: boolean;
  onSave?: () => void;
  onDiscuss?: () => void;
  footer?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col rounded-2xl border bg-card/70 p-4 shadow-card transition-all hover:border-primary/40">
      <div className="mb-2 flex items-center gap-2">
        {category && <Badge className="bg-primary-soft text-primary border-transparent">{category}</Badge>}
        {date && <span className="text-[11px] text-muted-foreground">{formatRelative(date)}</span>}
      </div>
      <a href={url} target="_blank" rel="noopener noreferrer" className="group">
        <h3 className="line-clamp-2 font-semibold leading-snug group-hover:text-primary">{title}</h3>
      </a>
      {meta && <p className="mt-1 text-xs text-muted-foreground">{meta}</p>}
      {summary && <p className="mt-2 line-clamp-3 text-sm text-muted-foreground">{summary}</p>}
      <div className="mt-3 flex items-center gap-1 pt-1">
        <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground">
          <ExternalLink className="h-3.5 w-3.5" /> Source
        </a>
        {onDiscuss && (
          <button onClick={onDiscuss} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground">
            <MessageSquare className="h-3.5 w-3.5" /> Discuss
          </button>
        )}
        <div className="ml-auto flex items-center gap-1">
          {footer}
          {onSave && (
            <Button variant={saved ? "soft" : "ghost"} size="sm" onClick={onSave} className={cn(saved && "text-primary")}>
              {saved ? <BookmarkCheck className="h-3.5 w-3.5" /> : <Bookmark className="h-3.5 w-3.5" />}
              {saved ? "Saved" : "Save"}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}