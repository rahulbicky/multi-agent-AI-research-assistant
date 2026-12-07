import * as React from "react";
import { useNavigate } from "react-router-dom";
import { Compass, Download, FileText, FolderPlus, Loader2, MessageSquare, Play, Trash2 } from "lucide-react";
import { libraryApi, workspaceApi } from "@/lib/api";
import type { ResearchReport, ToolDef } from "@/lib/types";
import { downloadText, formatRelative } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { Markdown } from "@/components/common/Markdown";
import { SelectionToolbar } from "@/components/chat/SelectionToolbar";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export default function WorkspacePage() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const [tools, setTools] = React.useState<ToolDef[]>([]);
  const [selected, setSelected] = React.useState<string>("");
  const [topic, setTopic] = React.useState("");
  const [secondary, setSecondary] = React.useState("");
  const reportContainerRef = React.useRef<HTMLDivElement | null>(null);
  const [useDocs, setUseDocs] = React.useState(false);
  const [running, setRunning] = React.useState(false);
  const [result, setResult] = React.useState<{ content: string; title: string; agent: string; report_id?: string | null } | null>(null);
  const [reports, setReports] = React.useState<ResearchReport[]>([]);
  const [projects, setProjects] = React.useState<any[]>([]);
  const [newProjName, setNewProjName] = React.useState("");
  const [activeProjId, setActiveProjId] = React.useState<string>("");

  React.useEffect(() => {
    workspaceApi.tools().then((r) => {
      setTools(r.tools);
      if (r.tools[0]) setSelected(r.tools[0].id);
    });
    libraryApi.reports().then((r) => setReports(r.reports)).catch(() => undefined);
    workspaceApi.projects().then((r) => setProjects(r.projects || [])).catch(() => undefined);
  }, []);

  const activeTool = tools.find((t) => t.id === selected);
  const { setPageContext, openContextual } = useFloatingChat();

  React.useEffect(() => {
    setPageContext({
      pageId: "research_workspace",
      pageTitle: "Research Workspace",
      itemTitle: result?.title || activeTool?.id || "Research Tools",
      itemType: result ? "research report" : "workflow",
      itemContent: result?.content?.slice(0, 3000) || activeTool?.desc || "",
    });
  }, [activeTool, result, setPageContext]);

  const run = async () => {
    if (!selected || !topic.trim()) {
      toast({ title: "Enter a topic to run the tool", variant: "error" });
      return;
    }
    setRunning(true);
    setResult(null);
    try {
      const res = await workspaceApi.run({
        tool_id: selected,
        topic: topic.trim(),
        secondary_topic: secondary.trim(),
        use_documents: useDocs,
        save_report: true,
      });
      setResult({ content: res.content, title: res.title, agent: res.agent, report_id: res.report_id });
      toast({ title: "Research complete", description: res.report_id ? "Saved to library" : undefined, variant: "success" });
      libraryApi.reports().then((r) => setReports(r.reports)).catch(() => undefined);
    } catch (err) {
      toast({ title: "Run failed", description: String(err), variant: "error" });
    } finally {
      setRunning(false);
    }
  };

  const exportResult = () => {
    if (!result) return;
    downloadText(`${result.title.replace(/[^\w\s-]/g, "").slice(0, 40)}.md`, result.content, "text/markdown");
  };

  const removeReport = async (id: string) => {
    await libraryApi.deleteReport(id);
    setReports((prev) => prev.filter((r) => r.report_id !== id));
    toast({ title: "Report deleted", variant: "success" });
  };

  const createProj = async () => {
    if (!newProjName.trim()) return;
    try {
      const res = await workspaceApi.createProject(newProjName.trim(), topic.trim());
      setProjects((prev) => [res.project, ...prev]);
      setActiveProjId(res.project.project_id);
      setNewProjName("");
      toast({ title: "Research project created", variant: "success" });
    } catch {
      toast({ title: "Could not create project", variant: "error" });
    }
  };

  const removeProj = async (pid: string) => {
    await workspaceApi.deleteProject(pid);
    setProjects((prev) => prev.filter((p) => p.project_id !== pid));
    if (activeProjId === pid) setActiveProjId("");
  };

  return (
    <div>
      <PageHeader
        title="Research Workspace"
        subtitle="Multi-agent Deep Research, Paper Analysis, Comparison, Gap Finder & Literature Review"
        icon={<Compass className="h-5 w-5" />}
      />

      {/* Research Projects Bar */}
      <div className="mb-5 flex flex-wrap items-center gap-2 rounded-2xl border bg-card/70 p-3">
        <span className="text-xs font-semibold text-muted-foreground">Projects:</span>
        {projects.map((p) => (
          <span
            key={p.project_id}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs",
              activeProjId === p.project_id ? "border-primary bg-primary-soft text-primary font-medium" : "bg-background/70",
            )}
          >
            <button onClick={() => { setActiveProjId(p.project_id); if (p.topic && !topic) setTopic(p.topic); }}>
              {p.name}
            </button>
            <button onClick={() => removeProj(p.project_id)} className="text-muted-foreground hover:text-destructive" aria-label="Delete project">
              ×
            </button>
          </span>
        ))}
        <div className="ml-auto flex items-center gap-1.5">
          <Input
            value={newProjName}
            onChange={(e) => setNewProjName(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && void createProj()}
            placeholder="New project name…"
            className="h-8 w-44 text-xs"
          />
          <Button size="sm" variant="outline" onClick={createProj} disabled={!newProjName.trim()}>
            <FolderPlus className="h-3.5 w-3.5" /> Add
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        {/* Controls */}
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-2">
            {tools.length === 0
              ? Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-16 rounded-xl" />)
              : tools.map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setSelected(t.id)}
                    className={cn(
                      "rounded-xl border p-3 text-left text-xs transition-all",
                      selected === t.id ? "border-primary bg-primary-soft shadow-accent" : "bg-card/70 hover:border-primary/40",
                    )}
                  >
                    <div className="text-lg">{t.icon}</div>
                    <p className="mt-1 font-semibold leading-tight">{t.id}</p>
                  </button>
                ))}
          </div>

          <Card>
            <CardContent className="space-y-3 pt-5">
              {activeTool && <p className="text-xs text-muted-foreground">{activeTool.desc}</p>}
              <Textarea
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder={activeTool?.placeholder || "Enter a research topic…"}
                className="min-h-[90px]"
              />
              {selected === "Paper Comparison" && (
                <Input value={secondary} onChange={(e) => setSecondary(e.target.value)} placeholder="Second paper / model / method…" />
              )}
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={useDocs} onChange={(e) => setUseDocs(e.target.checked)} className="h-4 w-4 accent-[hsl(var(--primary))]" />
                Use uploaded documents as context
              </label>
              <Button onClick={run} disabled={running || !topic.trim()} className="w-full">
                {running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                {running ? "Running agent…" : "Run & Save Report"}
              </Button>
            </CardContent>
          </Card>
        </div>

        {/* Output */}
        <div className="space-y-4">
          {running ? (
            <Card className="p-6">
              <div className="flex items-center gap-2 text-primary">
                <Loader2 className="h-4 w-4 animate-spin" /> Agent is researching and synthesizing…
              </div>
              <div className="mt-4 space-y-2">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-5/6" />
                <Skeleton className="h-4 w-2/3" />
              </div>
            </Card>
          ) : result ? (
            <Card>
              <CardContent className="pt-5">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Badge>{result.agent}</Badge>
                    <h3 className="font-semibold">{result.title}</h3>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Button variant="ghost" size="sm" onClick={openContextual}>
                      <MessageSquare className="h-3.5 w-3.5" /> Ask AI
                    </Button>
                    <Button variant="outline" size="sm" onClick={exportResult}>
                      <Download className="h-3.5 w-3.5" /> .MD
                    </Button>
                    {result.report_id && (
                      <a
                        href={libraryApi.exportReportUrl(result.report_id, "pdf")}
                        className="inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium hover:bg-muted"
                      >
                        <Download className="h-3.5 w-3.5" /> .PDF
                      </a>
                    )}
                    <Button variant="soft" size="sm" onClick={() => navigate("/chat")}>
                      Discuss in Chat
                    </Button>
                  </div>
                </div>
                <div ref={reportContainerRef}>
                  <SelectionToolbar containerRef={reportContainerRef} sourceTitle={result.title} />
                  <Markdown content={result.content} className="prose-chat" />
                </div>
              </CardContent>
            </Card>
          ) : (
            <EmptyState
              icon={<FileText className="h-6 w-6" />}
              title="Your research output appears here"
              description="Pick a tool, enter a topic, and run it. Reports are automatically saved to your library."
            />
          )}

          {/* Recent reports */}
          <div>
            <h3 className="mb-2 text-sm font-semibold text-muted-foreground">Recent Reports</h3>
            {reports.length === 0 ? (
              <p className="text-xs text-muted-foreground">No saved reports yet.</p>
            ) : (
              <div className="space-y-2">
                {reports.slice(0, 6).map((r) => (
                  <div key={r.report_id} className="flex items-center gap-2 rounded-xl border bg-card/70 p-3">
                    <FileText className="h-4 w-4 shrink-0 text-primary" />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{r.title}</p>
                      <p className="text-[11px] text-muted-foreground">{r.report_type} · {formatRelative(r.created_at)}</p>
                    </div>
                    <Button variant="ghost" size="icon" onClick={() => downloadText(`${r.report_id}.md`, r.content, "text/markdown")} aria-label="Download">
                      <Download className="h-4 w-4" />
                    </Button>
                    <Button variant="ghost" size="icon" onClick={() => removeReport(r.report_id)} aria-label="Delete">
                      <Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}