import * as React from "react";
import { Building2, ExternalLink, MessageSquare, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { organizationsApi } from "@/lib/api";
import { formatDate, formatRelative } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { FilterPills } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { SkeletonGrid } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";

const GROUPS = ["All", "Space & Scientific", "AI Companies & Labs", "Academic Research"];

export default function OrganizationsPage() {
  const { toast } = useUI();
  const { setPageContext, openContextual } = useFloatingChat();
  const [orgs, setOrgs] = React.useState<any[]>([]);
  const [group, setGroup] = React.useState("All");
  const [query, setQuery] = React.useState("");
  const [lastUpdated, setLastUpdated] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [refreshing, setRefreshing] = React.useState(false);
  const [selectedOrg, setSelectedOrg] = React.useState<any | null>(null);

  const load = React.useCallback(async (force = false) => {
    setLoading(true);
    try {
      const res = await organizationsApi.list("", "", force);
      setOrgs(res.items || []);
      setLastUpdated(res.last_updated_iso || "");
    } catch {
      toast({ title: "Could not load organization intelligence", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  React.useEffect(() => {
    void load(false);
  }, [load]);

  React.useEffect(() => {
    const active = selectedOrg || orgs[0];
    setPageContext({
      pageId: "organizations",
      pageTitle: "Organization Intelligence",
      itemTitle: active?.name || "AI Organizations",
      itemType: active?.group || "organization",
      itemUrl: active?.url || "",
      itemContent: active?.items?.length
        ? active.items
            .slice(0, 6)
            .map((it: any) => `- [${it.item_type}] ${it.title} (${it.published_date || "recent"}) — ${it.url}`)
            .join("\n")
        : `Monitoring ${orgs.length} AI, space, and academic research organizations.`,
    });
  }, [selectedOrg, orgs, setPageContext]);

  const onRefresh = async () => {
    setRefreshing(true);
    try {
      const res = await organizationsApi.refresh();
      setOrgs(res.feed?.items || []);
      setLastUpdated(res.feed?.last_updated_iso || "");
      toast({ title: "Organizations refreshed", variant: "success" });
    } catch {
      toast({ title: "Refresh failed", variant: "error" });
    } finally {
      setRefreshing(false);
    }
  };

  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    return orgs.filter((o) => {
      if (group !== "All" && o.group !== group) return false;
      if (!q) return true;
      return (
        (o.name || "").toLowerCase().includes(q) ||
        (o.items || []).some((it: any) => (it.title || "").toLowerCase().includes(q))
      );
    });
  }, [orgs, group, query]);

  const askAboutOrg = (org: any) => {
    setPageContext({
      pageId: "organizations",
      pageTitle: "Organization Intelligence",
      itemTitle: org.name,
      itemType: org.group,
      itemUrl: org.url,
      itemContent: (org.items || [])
        .slice(0, 6)
        .map((it: any) => `- [${it.item_type}] ${it.title} (${it.published_date || "recent"}): ${it.summary || ""} (${it.url})`)
        .join("\n"),
    });
    openContextual();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        icon={<Building2 className="h-5 w-5" />}
        title="AI Organization Intelligence"
        subtitle="Track NASA, ISRO, ESA, leading AI labs, and top research universities"
        actions={
          <div className="flex items-center gap-2">
            {lastUpdated && (
              <span className="hidden text-xs text-muted-foreground sm:inline">
                Updated {formatRelative(lastUpdated)}
              </span>
            )}
            <Button variant="outline" size="sm" onClick={onRefresh} disabled={refreshing}>
              <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} /> Refresh
            </Button>
          </div>
        }
      />

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <FilterPills items={GROUPS} active={group} onChange={setGroup} />
        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter organizations or topics…"
            className="pl-8"
          />
        </div>
      </div>

      {loading ? (
        <SkeletonGrid count={6} />
      ) : filtered.length === 0 ? (
        <EmptyState icon={<Building2 className="h-6 w-6" />} title="No matching organizations" description="Try another group or search query." />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {filtered.map((org) => (
            <div key={org.id} className="flex flex-col justify-between rounded-2xl border bg-card/75 p-5 shadow-card transition-all hover:border-primary/40">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Badge variant="default">{org.group}</Badge>
                    <h3 className="mt-2 text-base font-semibold">{org.name}</h3>
                  </div>
                  <span className="rounded-full bg-primary-soft px-2.5 py-0.5 text-[11px] font-medium text-primary">
                    {org.items?.length || 0} updates
                  </span>
                </div>
                <div className="mt-3 space-y-2">
                  {(org.items || []).slice(0, 3).map((it: any, idx: number) => (
                    <a
                      key={idx}
                      href={it.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block rounded-lg border bg-background/60 p-2.5 text-xs transition-colors hover:border-primary/40"
                    >
                      <div className="flex items-center justify-between gap-2 text-[10px] text-muted-foreground">
                        <span className="uppercase">{it.item_type}</span>
                        <span>{formatDate(it.published_date) || "Recent"}</span>
                      </div>
                      <p className="mt-0.5 line-clamp-2 font-medium text-foreground">{it.title}</p>
                    </a>
                  ))}
                  {(!org.items || org.items.length === 0) && (
                    <p className="py-4 text-center text-xs text-muted-foreground">
                      Syncing latest publications &amp; announcements…
                    </p>
                  )}
                </div>
              </div>
              <div className="mt-4 flex items-center justify-between border-t pt-3">
                <button
                  onClick={() => setSelectedOrg(org)}
                  className="text-xs font-medium text-primary hover:underline"
                >
                  Explore details →
                </button>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => askAboutOrg(org)}
                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-primary"
                  >
                    <MessageSquare className="h-3.5 w-3.5" /> Ask AI
                  </button>
                  <a
                    href={org.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                  >
                    Site <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Dialog open={!!selectedOrg} onClose={() => setSelectedOrg(null)} title={selectedOrg?.name || "Organization"}>
        {selectedOrg && (
          <div className="max-h-[70vh] space-y-3 overflow-y-auto pr-1">
            <div className="flex items-center justify-between">
              <Badge>{selectedOrg.group}</Badge>
              <Button size="sm" variant="outline" onClick={() => askAboutOrg(selectedOrg)}>
                <MessageSquare className="h-3.5 w-3.5" /> Ask AI about {selectedOrg.name}
              </Button>
            </div>
            {(selectedOrg.items || []).map((it: any, idx: number) => (
              <div key={idx} className="rounded-xl border bg-background/60 p-3 text-sm">
                <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                  <Badge variant={it.is_official ? "success" : "outline"}>
                    {it.is_official ? <><ShieldCheck className="mr-1 h-3 w-3" /> Official / Academic</> : it.source}
                  </Badge>
                  <span>{formatDate(it.published_date) || "Recent"}</span>
                </div>
                <p className="mt-1.5 font-medium">{it.title}</p>
                {it.summary && <p className="mt-1 text-xs text-muted-foreground">{it.summary}</p>}
                <a
                  href={it.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-2 inline-flex items-center gap-1 text-xs text-primary hover:underline"
                >
                  Open original source <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            ))}
          </div>
        )}
      </Dialog>
    </div>
  );
}
