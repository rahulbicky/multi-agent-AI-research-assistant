import * as React from "react";
import { ExternalLink, Flag, Landmark, MessageSquare, ShieldCheck } from "lucide-react";
import { indiaApi } from "@/lib/api";
import type { FeedResponse } from "@/lib/types";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { DiscoveryCard } from "@/components/discovery/DiscoveryCard";
import { FilterPills } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SkeletonGrid } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDate } from "@/lib/utils";
import { useNavigate } from "react-router-dom";

const STATUS_STYLE: Record<string, string> = {
  operational: "bg-emerald-500/15 text-emerald-500",
  launched: "bg-sky-500/15 text-sky-500",
  approved: "bg-violet-500/15 text-violet-500",
  announced: "bg-amber-500/15 text-amber-500",
  proposed: "bg-slate-500/15 text-slate-400",
  update: "bg-primary-soft text-primary",
};

function isOfficial(url = "", publisher = "") {
  return /gov\.in|indiaai|meity|pib\.gov|cdac|bhashini/i.test(url) || /government|meity|indiaai|cdac|pib/i.test(publisher);
}

export default function IndiaPage() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const [ecosystem, setEcosystem] = React.useState<any[]>([]);
  const [updates, setUpdates] = React.useState<FeedResponse | null>(null);
  const [filters, setFilters] = React.useState<string[]>(["All"]);
  const [filter, setFilter] = React.useState("All");
  const [loading, setLoading] = React.useState(true);
  const { setPageContext } = useFloatingChat();

  React.useEffect(() => {
    const top = ecosystem[0] || updates?.items?.[0];
    setPageContext({
      pageId: "india_ai_discovery",
      pageTitle: "India AI Discovery",
      itemTitle: top?.title || top?.headline || "IndiaAI Mission & Ecosystem",
      itemType: "india_ai_initiative",
      itemUrl: top?.url || "",
      itemContent: ecosystem
        .slice(0, 5)
        .map((e) => `- ${e.title}: ${e.summary || ""}`)
        .join("\n"),
    });
  }, [ecosystem, updates, filter, setPageContext]);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const [eco, upd, f] = await Promise.all([indiaApi.ecosystem(), indiaApi.updates(), indiaApi.filters()]);
      setEcosystem(eco.items);
      setUpdates(upd);
      setFilters(f.filters || ["All"]);
    } catch {
      toast({ title: "Could not load India AI data", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const ecoFiltered = ecosystem.filter((e) => filter === "All" || e.category === filter);
  const updatesFiltered = (updates?.items || []).filter((u: any) => filter === "All" || u.status === filter || u.category === filter);

  return (
    <div>
      <PageHeader
        title="India AI Discovery"
        subtitle="Official government initiatives and private-sector developments"
        icon={<Flag className="h-5 w-5" />}
        actions={<Button variant="outline" size="sm" onClick={load}>Refresh</Button>}
      />

      <div className="mb-5 flex flex-wrap items-center gap-2">
        <Badge variant="success" className="gap-1"><ShieldCheck className="h-3.5 w-3.5" /> Official government</Badge>
        <Badge variant="secondary" className="gap-1"><Landmark className="h-3.5 w-3.5" /> Schemes & policies</Badge>
        <span className="text-xs text-muted-foreground">Source links and publication dates are preserved from original publishers.</span>
      </div>

      <FilterPills items={filters} active={filter} onChange={setFilter} className="mb-5" />

      {/* Official ecosystem */}
      <section className="mb-8">
        <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold">
          <ShieldCheck className="h-5 w-5 text-success" /> Government Initiatives & Institutions
        </h2>
        {loading ? (
          <SkeletonGrid count={6} />
        ) : ecoFiltered.length === 0 ? (
          <EmptyState icon={<Landmark className="h-6 w-6" />} title="No initiatives in this category" />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {ecoFiltered.map((e, i) => (
              <div key={i} className="flex flex-col rounded-2xl border bg-card/70 p-4 shadow-card">
                <div className="mb-2 flex items-center gap-2">
                  <Badge variant="success" className="gap-1"><ShieldCheck className="h-3 w-3" /> Official</Badge>
                  <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${STATUS_STYLE[e.status] || "bg-muted text-muted-foreground"}`}>{e.status}</span>
                </div>
                <a href={e.url} target="_blank" rel="noopener noreferrer" className="group">
                  <h3 className="font-semibold leading-snug group-hover:text-primary">{e.title}</h3>
                </a>
                <p className="mt-1 text-xs text-muted-foreground">{e.category}</p>
                <p className="mt-2 line-clamp-3 flex-1 text-sm text-muted-foreground">{e.summary}</p>
                <div className="mt-3 flex items-center justify-between">
                  <a href={e.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                    <ExternalLink className="h-3.5 w-3.5" /> Official source
                  </a>
                  <button
                    onClick={() => navigate(`/chat?prompt=${encodeURIComponent(`Explain India's ${e.title} initiative: ${e.summary}`)}`)}
                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
                  >
                    <MessageSquare className="h-3.5 w-3.5" /> Ask AI
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Live updates */}
      <section>
        <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold">
          <Landmark className="h-5 w-5 text-primary" /> Government Announcements & Live Updates
        </h2>
        {loading ? (
          <SkeletonGrid count={6} />
        ) : updatesFiltered.length === 0 ? (
          <EmptyState icon={<Flag className="h-6 w-6" />} title="No updates available" />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {updatesFiltered.map((u: any, i: number) => {
              const official = isOfficial(u.url, u.publisher);
              return (
                <div key={i} className="flex flex-col rounded-2xl border bg-card/70 p-4 shadow-card">
                  <div className="mb-2 flex items-center gap-2">
                    <Badge variant={official ? "success" : "secondary"} className="gap-1">
                      {official ? <ShieldCheck className="h-3 w-3" /> : <Landmark className="h-3 w-3" />}
                      {official ? "Official" : "Private / Media"}
                    </Badge>
                    {u.status && <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${STATUS_STYLE[u.status] || "bg-muted text-muted-foreground"}`}>{u.status}</span>}
                  </div>
                  <a href={u.url} target="_blank" rel="noopener noreferrer" className="group">
                    <h3 className="line-clamp-2 font-semibold leading-snug group-hover:text-primary">{u.headline || u.title}</h3>
                  </a>
                  <p className="mt-1 text-xs text-muted-foreground">{u.publisher} · {formatDate(u.published_date)}</p>
                  <p className="mt-2 line-clamp-3 flex-1 text-sm text-muted-foreground">{u.summary}</p>
                  <div className="mt-3 flex items-center justify-between">
                    <a href={u.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-primary hover:underline">
                      <ExternalLink className="h-3.5 w-3.5" /> Source
                    </a>
                    <button
                      onClick={() => navigate(`/chat?prompt=${encodeURIComponent(`Analyze this India AI update: ${u.headline || u.title} (${u.url})`)}`)}
                      className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
                    >
                      <MessageSquare className="h-3.5 w-3.5" /> Ask AI
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}