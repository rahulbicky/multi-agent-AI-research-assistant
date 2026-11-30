import { ExternalLink, FileText, Globe2 } from "lucide-react";
import type { SourceBundle } from "@/lib/types";

export function SourcesPanel({ sources }: { sources: SourceBundle }) {
  const web = sources.web || [];
  const docs = Object.entries(sources.documents || {});
  if (web.length === 0 && docs.length === 0) return null;
  return (
    <div className="mt-3 rounded-lg border bg-muted/30 p-3">
      <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sources & Citations</p>
      {web.length > 0 && (
        <ul className="space-y-1">
          {web.map((s, i) => (
            <li key={i}>
              <a
                href={s.link}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1.5 text-sm text-primary hover:underline"
              >
                <Globe2 className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate">{s.title}</span>
                <ExternalLink className="h-3 w-3 shrink-0 opacity-60" />
              </a>
            </li>
          ))}
        </ul>
      )}
      {docs.length > 0 && (
        <div className="mt-2 space-y-1">
          {docs.map(([src, pages]) => (
            <div key={src} className="flex items-center gap-1.5 text-sm text-muted-foreground">
              <FileText className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{src}</span>
              {pages.length > 0 && <span className="text-xs">· p. {pages.join(", ")}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}