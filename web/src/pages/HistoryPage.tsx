import * as React from "react";
import { useNavigate } from "react-router-dom";
import { Activity, Clock, FileText, History as HistoryIcon } from "lucide-react";
import { conversationsApi, libraryApi, systemApi } from "@/lib/api";
import type { Activity as ActivityT, ResearchReport, Thread } from "@/lib/types";
import { formatRelative } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { Tabs } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";

type TabId = "sessions" | "papers" | "comparisons" | "reports" | "activities";

export default function HistoryPage() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const [tab, setTab] = React.useState<TabId>("sessions");
  const [loading, setLoading] = React.useState(true);
  const [threads, setThreads] = React.useState<Thread[]>([]);
  const [reports, setReports] = React.useState<ResearchReport[]>([]);
  const [activities, setActivities] = React.useState<ActivityT[]>([]);
  const { setPageContext } = useFloatingChat();

  React.useEffect(() => {
    setPageContext({
      pageId: "research_history",
      pageTitle: "Research History",
      itemTitle: `${threads.length} sessions · ${reports.length} reports`,
      itemType: tab,
      itemContent: threads
        .slice(0, 6)
        .map((t) => `- ${t.title}`)
        .join("\n"),
    });
  }, [tab, threads, reports, setPageContext]);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const [t, r, a] = await Promise.all([conversationsApi.list(), libraryApi.reports(), systemApi.activities(60)]);
      setThreads(t.threads);
      setReports(r.reports);
      setActivities(a.activities);
    } catch {
      toast({ title: "Could not load history", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  React.useEffect(() => {
    void load();
  }, [load]);

  const byType = (type: string) => reports.filter((r) => r.report_type === type);
  const renderReports = (items: ResearchReport[]) =>
    items.length === 0 ? (
      <EmptyState icon={<FileText className="h-6 w-6" />} title="Nothing here yet" />
    ) : (
      <div className="space-y-2">
        {items.map((r) => (
          <button key={r.report_id} onClick={() => navigate("/workspace")} className="flex w-full items-center gap-3 rounded-xl border bg-card/70 p-3 text-left hover:border-primary/40">
            <FileText className="h-4 w-4 text-primary" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{r.title}</p>
              <p className="text-[11px] text-muted-foreground">{formatRelative(r.created_at)}</p>
            </div>
            <Badge>{r.report_type}</Badge>
          </button>
        ))}
      </div>
    );

  return (
    <div>
      <PageHeader title="Research History" subtitle="Your sessions, analyses, comparisons, reports and activity" icon={<HistoryIcon className="h-5 w-5" />} />

      <Tabs
        active={tab}
        onChange={(id) => setTab(id as TabId)}
        items={[
          { id: "sessions", label: "Sessions", count: threads.length },
          { id: "papers", label: "Paper Analysis", count: byType("Paper Analysis").length },
          { id: "comparisons", label: "Comparisons", count: byType("Paper Comparison").length },
          { id: "reports", label: "Reports", count: reports.length },
          { id: "activities", label: "Activity", count: activities.length },
        ]}
        className="mb-5"
      />

      {loading ? (
        <div className="space-y-2">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-14 rounded-xl" />)}</div>
      ) : (
        <>
          {tab === "sessions" &&
            (threads.length === 0 ? (
              <EmptyState icon={<Clock className="h-6 w-6" />} title="No sessions yet" description="Start a conversation to see it here." />
            ) : (
              <div className="space-y-2">
                {threads.map((t) => (
                  <button key={t.thread_id} onClick={() => navigate(`/chat/${t.thread_id}`)} className="flex w-full items-center gap-3 rounded-xl border bg-card/70 p-3 text-left hover:border-primary/40">
                    <HistoryIcon className="h-4 w-4 text-primary" />
                    <p className="min-w-0 flex-1 truncate text-sm font-medium">{t.title || "Chat"}</p>
                    <span className="text-[11px] text-muted-foreground">{formatRelative(t.updated_at)}</span>
                  </button>
                ))}
              </div>
            ))}

          {tab === "papers" && renderReports(byType("Paper Analysis"))}
          {tab === "comparisons" && renderReports(byType("Paper Comparison"))}
          {tab === "reports" && renderReports(reports)}

          {tab === "activities" &&
            (activities.length === 0 ? (
              <EmptyState icon={<Activity className="h-6 w-6" />} title="No activity yet" />
            ) : (
              <div className="space-y-1">
                {activities.map((a) => (
                  <div key={a.id} className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm hover:bg-muted/50">
                    <span className="h-2 w-2 rounded-full bg-primary" />
                    <span className="font-medium">{a.title}</span>
                    {a.detail && <span className="text-xs text-muted-foreground">· {a.detail}</span>}
                    <span className="ml-auto text-[11px] text-muted-foreground">{formatRelative(a.created_at)}</span>
                  </div>
                ))}
              </div>
            ))}
        </>
      )}
    </div>
  );
}