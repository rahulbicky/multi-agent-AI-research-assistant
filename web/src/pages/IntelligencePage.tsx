import * as React from "react";
import { useNavigate } from "react-router-dom";
import { Bookmark, BookmarkCheck, Check, GitCompare, Globe2, Loader2, Sparkles } from "lucide-react";
import { discoveryApi, libraryApi, workspaceApi } from "@/lib/api";
import type { FeedResponse, PaperItem } from "@/lib/types";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { DiscoveryCard } from "@/components/discovery/DiscoveryCard";
import { Markdown } from "@/components/common/Markdown";
import { Tabs, FilterPills } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { SkeletonGrid } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { cn } from "@/lib/utils";

type TabId = "papers" | "news" | "models" | "industry" | "digest";

export default function IntelligencePage() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const [tab, setTab] = React.useState<TabId>("papers");
  const [feeds, setFeeds] = React.useState<Record<string, FeedResponse>>({});
  const [loading, setLoading] = React.useState(true);
  const [category, setCategory] = React.useState("All");
  const [categories, setCategories] = React.useState<string[]>(["All"]);
  const [saved, setSaved] = React.useState<Set<string>>(new Set());

  const [analyze, setAnalyze] = React.useState<{ paper: PaperItem; data: any; loading: boolean } | null>(null);
  const [compareIds, setCompareIds] = React.useState<string[]>([]);
  const [compareResult, setCompareResult] = React.useState<string | null>(null);
  const { setPageContext, openContextual } = useFloatingChat();

  React.useEffect(() => {
    const items = (feeds[tab]?.items || []) as any[];
    const topItem = analyze?.paper || items[0];
    setPageContext({
      pageId: "ai_intelligence_hub",
      pageTitle: "AI Intelligence Hub",
      itemTitle: topItem?.title || topItem?.headline || `${tab} stream`,
      itemType: tab,
      itemUrl: topItem?.url || "",
      itemContent: topItem
        ? `${topItem.summary || topItem.groq_summary || ""}\n\nTop ${items.length} items loaded in ${tab} (${category}).`
        : `Viewing ${tab} tab in AI Intelligence Hub.`,
    });
  }, [tab, category, feeds, analyze, setPageContext]);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const [papers, news, models, github, cats] = await Promise.all([
        discoveryApi.papers(),
        discoveryApi.news(),
        discoveryApi.models(),
        discoveryApi.github(),
        discoveryApi.categories(),
      ]);
      setFeeds({ papers, news, models, github });
      setCategories(cats.research_categories || ["All"]);
    } catch {
      toast({ title: "Could not load feeds", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const refresh = async (feed: string) => {
    toast({ title: "Refreshing feed…", variant: "default" });
    await discoveryApi.refresh(feed);
    await load();
    toast({ title: "Feed refreshed", variant: "success" });
  };

  const keyOf = (x: any) => x.item_key || x.url || x.title;
  const isSaved = (x: any) => saved.has(keyOf(x));

  const save = async (item: any, type: string) => {
    const k = keyOf(item);
    try {
      if (saved.has(k)) {
        toast({ title: "Already in library", variant: "default" });
        return;
      }
      await libraryApi.saveItem(item, type);
      setSaved((prev) => new Set(prev).add(k));
      toast({ title: "Saved to library", variant: "success" });
    } catch {
      toast({ title: "Save failed", variant: "error" });
    }
  };

  const discuss = (prompt: string) => navigate(`/chat?prompt=${encodeURIComponent(prompt)}`);

  const openAnalyze = async (paper: PaperItem) => {
    setAnalyze({ paper, data: null, loading: true });
    try {
      const data = await discoveryApi.analyze(paper);
      setAnalyze({ paper, data, loading: false });
    } catch (err) {
      setAnalyze({ paper, data: { error: String(err) }, loading: false });
    }
  };

  const toggleCompare = (k: string) => {
    setCompareIds((prev) => (prev.includes(k) ? prev.filter((x) => x !== k) : prev.length < 2 ? [...prev, k] : prev));
  };

  const runCompare = async () => {
    const items = (feeds.papers?.items || []).filter((p) => compareIds.includes(keyOf(p)));
    if (items.length < 2) return;
    setCompareResult("Comparing…");
    try {
      const res = await workspaceApi.run({ tool_id: "Paper Comparison", topic: items[0].title, secondary_topic: items[1].title, save_report: false });
      setCompareResult(res.content);
    } catch (err) {
      setCompareResult(`⚠️ ${String(err)}`);
    }
  };

  const papers = (feeds.papers?.items || []).filter((p) => category === "All" || p.category === category);

  return (
    <div>
      <PageHeader
        title="AI Intelligence Hub"
        subtitle="New models, breakthroughs, tools, open-source projects and global AI news"
        icon={<Globe2 className="h-5 w-5" />}
        actions={
          <>
            {tab === "papers" && compareIds.length === 2 && (
              <Button size="sm" onClick={runCompare}>
                <GitCompare className="h-4 w-4" /> Compare selected
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={() => refresh(tab === "models" ? "models" : tab === "news" ? "news" : "papers")}>
              <Loader2 className="h-4 w-4" /> Refresh
            </Button>
          </>
        }
      />

      <Tabs
        active={tab}
        onChange={(id) => setTab(id as TabId)}
        items={[
          { id: "papers", label: "Papers", count: feeds.papers?.items.length },
          { id: "news", label: "News", count: feeds.news?.items.length },
          { id: "models", label: "Models & Repos", count: (feeds.models?.items.length || 0) + (feeds.github?.items.length || 0) },
          { id: "industry", label: "Industry" },
          { id: "digest", label: "Daily Digest" },
        ]}
        className="mb-5"
      />

      {tab === "papers" && (
        <div className="space-y-4">
          <FilterPills items={categories} active={category} onChange={setCategory} />
          {loading ? (
            <SkeletonGrid count={6} />
          ) : papers.length === 0 ? (
            <EmptyState icon={<Globe2 className="h-6 w-6" />} title="No papers found" description="Try another category or refresh the feed." />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {papers.map((p) => {
                const k = keyOf(p);
                const selected = compareIds.includes(k);
                return (
                  <div key={k} className={cn("relative", selected && "rounded-2xl ring-2 ring-primary")}>
                    <button
                      onClick={() => toggleCompare(k)}
                      className="absolute right-2 top-2 z-10 flex h-6 w-6 items-center justify-center rounded-md border bg-background/80 text-muted-foreground hover:text-primary"
                      title="Select to compare"
                    >
                      {selected ? <Check className="h-3.5 w-3.5 text-primary" /> : <GitCompare className="h-3.5 w-3.5" />}
                    </button>
                    <DiscoveryCard
                      title={p.title}
                      category={p.category}
                      date={p.published_date}
                      meta={Array.isArray(p.authors) ? p.authors.join(", ") : p.authors}
                      summary={p.summary}
                      url={p.url}
                      saved={isSaved(p)}
                      onSave={() => save(p, "paper")}
                      onDiscuss={() => {
                        setPageContext({
                          pageId: "ai_intelligence_hub",
                          pageTitle: "AI Intelligence Hub",
                          itemTitle: p.title,
                          itemType: "research paper",
                          itemUrl: p.url,
                          itemContent: `Authors: ${Array.isArray(p.authors) ? p.authors.join(", ") : p.authors || "Unknown"}\nCategory: ${p.category || ""}\nPublished: ${p.published_date || ""}\nAbstract: ${p.summary || ""}`,
                        });
                        openContextual();
                      }}
                      footer={
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => openAnalyze(p)}
                            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-primary hover:bg-primary-soft"
                          >
                            <Sparkles className="h-3.5 w-3.5" /> Analyze
                          </button>
                          {(p as any).pdf_url && (
                            <a
                              href={(p as any).pdf_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="rounded-md border px-2 py-0.5 text-[11px] font-medium text-muted-foreground hover:text-primary"
                            >
                              PDF ↗
                            </a>
                          )}
                        </div>
                      }
                    />
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {tab === "news" && (
        <div>
          {loading ? (
            <SkeletonGrid count={6} />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {(feeds.news?.items || []).map((n: any) => (
                <DiscoveryCard
                  key={keyOf(n)}
                  title={n.headline || n.title}
                  category={`${n.category || "AI News"} · ${n.is_official ? "Official" : "Media"}`}
                  date={n.published_date}
                  meta={n.organization ? `${n.organization} (${n.publisher})` : n.publisher}
                  summary={n.summary}
                  url={n.url}
                  saved={isSaved(n)}
                  onSave={() => save(n, "news")}
                  onDiscuss={() => {
                    setPageContext({
                      pageId: "ai_intelligence_hub",
                      pageTitle: "AI Intelligence Hub",
                      itemTitle: n.headline || n.title,
                      itemType: n.is_official ? "official announcement" : "news article",
                      itemUrl: n.url,
                      itemContent: `Source: ${n.publisher} (${n.is_official ? "Official" : "Third-party media"})\nDate: ${n.published_date || ""}\nSummary: ${n.summary || ""}`,
                    });
                    openContextual();
                  }}
                />
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "models" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div>
            <h3 className="mb-3 text-sm font-semibold text-muted-foreground">New & Trending Models</h3>
            {loading ? <SkeletonGrid count={3} /> : (
              <div className="space-y-3">
                {(feeds.models?.items || []).map((m: any) => (
                  <DiscoveryCard key={keyOf(m)} title={m.title} category={m.category} date={m.published_date} meta={m.publisher} summary={m.summary} url={m.url} saved={isSaved(m)} onSave={() => save(m, "model")} onDiscuss={() => discuss(`Tell me about the AI model: ${m.title}`)} />
                ))}
              </div>
            )}
          </div>
          <div>
            <h3 className="mb-3 text-sm font-semibold text-muted-foreground">Trending Open-Source</h3>
            {loading ? <SkeletonGrid count={3} /> : (
              <div className="space-y-3">
                {(feeds.github?.items || []).map((r: any) => (
                  <DiscoveryCard key={keyOf(r)} title={r.title} category={r.category} date={r.published_date} meta={r.publisher} summary={r.summary} url={r.url} saved={isSaved(r)} onSave={() => save(r, "repo")} onDiscuss={() => discuss(`Explain this open-source project: ${r.title} (${r.url})`)} />
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "industry" && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {loading ? <SkeletonGrid count={6} /> : (
            <>
              {[...(feeds.news?.items || []), ...(feeds.papers?.items || [])].slice(0, 18).map((x: any) => (
                <DiscoveryCard key={keyOf(x)} title={x.headline || x.title} category={x.category} date={x.published_date} summary={x.summary} url={x.url} saved={isSaved(x)} onSave={() => save(x, x.headline ? "news" : "paper")} onDiscuss={() => discuss(`Analyze: ${x.headline || x.title}`)} />
              ))}
            </>
          )}
        </div>
      )}

      {tab === "digest" && <DigestTab feeds={feeds} />}

      {/* Analyze dialog */}
      <Dialog open={!!analyze} onClose={() => setAnalyze(null)} title="Research Intelligence" className="max-w-2xl">
        {analyze?.loading ? (
          <div className="flex items-center gap-2 text-primary"><Loader2 className="h-4 w-4 animate-spin" /> Extracting structured intelligence…</div>
        ) : analyze?.data?.error ? (
          <p className="text-sm text-destructive">{analyze.data.error}</p>
        ) : analyze ? (
          <div className="space-y-3 text-sm">
            <h3 className="font-semibold">{analyze.paper.title}</h3>
            {[
              ["Problem", analyze.data.problem],
              ["Methodology", analyze.data.methodology],
              ["Datasets", (analyze.data.datasets || []).join(", ")],
              ["Results", analyze.data.results],
              ["Limitations", (analyze.data.limitations || []).join("; ")],
              ["Related Areas", (analyze.data.related_areas || []).join(", ")],
            ].map(([label, val]) => (
              <div key={label as string}>
                <p className="text-xs font-semibold uppercase tracking-wide text-primary">{label}</p>
                <p className="text-muted-foreground">{val || "—"}</p>
              </div>
            ))}
            <a href={analyze.paper.url} target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">Read original paper →</a>
          </div>
        ) : null}
      </Dialog>

      {/* Compare dialog */}
      <Dialog open={!!compareResult} onClose={() => setCompareResult(null)} title="Paper Comparison" className="max-w-3xl">
        <Markdown content={compareResult || ""} className="prose-chat max-h-[70vh] overflow-y-auto" />
      </Dialog>
    </div>
  );
}

function DigestTab({ feeds }: { feeds: Record<string, FeedResponse> }) {
  const { toast } = useUI();
  const [digest, setDigest] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const generate = async () => {
    setLoading(true);
    try {
      const res = await discoveryApi.digest(feeds.papers?.items || [], feeds.news?.items || [], []);
      setDigest(res.digest);
    } catch {
      toast({ title: "Digest failed", variant: "error" });
    } finally {
      setLoading(false);
    }
  };
  return (
    <div className="rounded-2xl border bg-card/70 p-6 shadow-card">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-semibold">Daily AI Digest</h3>
        <Button size="sm" onClick={generate} disabled={loading}>
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />} Generate
        </Button>
      </div>
      {digest ? <Markdown content={digest} className="prose-chat" /> : <p className="text-sm text-muted-foreground">Generate a grounded summary of today's papers and news.</p>}
    </div>
  );
}