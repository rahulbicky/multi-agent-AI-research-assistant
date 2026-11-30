import * as React from "react";
import { Activity, Bell, Cpu, Database, Moon, Plus, Settings as SettingsIcon, ShieldCheck, Sparkles, Sun, X } from "lucide-react";
import { systemApi } from "@/lib/api";
import type { SystemInfo } from "@/lib/types";
import { useUI } from "@/store/ui";
import { PageHeader } from "@/components/common/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

export default function SettingsPage() {
  const { theme, setTheme, toast } = useUI();
  const [info, setInfo] = React.useState<SystemInfo | null>(null);
  const [topics, setTopics] = React.useState<string[]>([]);
  const [draft, setDraft] = React.useState("");
  const [savingTopics, setSavingTopics] = React.useState(false);

  React.useEffect(() => {
    systemApi.info().then(setInfo).catch(() => undefined);
    systemApi.followedTopics().then((r) => setTopics(r.topics || [])).catch(() => undefined);
  }, []);

  const persistTopics = async (next: string[]) => {
    setTopics(next);
    setSavingTopics(true);
    try {
      await systemApi.setFollowedTopics(next);
    } catch {
      toast({ title: "Could not save topics", variant: "error" });
    } finally {
      setSavingTopics(false);
    }
  };

  const addTopic = () => {
    const t = draft.trim();
    if (!t || topics.includes(t)) return;
    void persistTopics([...topics, t]);
    setDraft("");
  };

  const themes: { id: "light" | "dark"; label: string; icon: React.ReactNode }[] = [
    { id: "light", label: "Light", icon: <Sun className="h-4 w-4" /> },
    { id: "dark", label: "Dark", icon: <Moon className="h-4 w-4" /> },
  ];

  return (
    <div>
      <PageHeader
        title="Settings"
        subtitle="Appearance, system information and research preferences"
        icon={<SettingsIcon className="h-5 w-5" />}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Appearance */}
        <Card>
          <CardContent className="space-y-4 pt-5">
            <div className="flex items-center gap-2">
              <Sun className="h-4 w-4 text-primary" />
              <h3 className="font-semibold">Appearance</h3>
            </div>
            <p className="text-sm text-muted-foreground">Choose a theme. Both are fully supported across every page.</p>
            <div className="grid grid-cols-2 gap-3">
              {themes.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setTheme(t.id)}
                  className={cn(
                    "flex items-center gap-2 rounded-xl border p-4 text-sm font-medium transition-all",
                    theme === t.id ? "border-primary bg-primary-soft text-primary shadow-accent" : "bg-card/70 hover:border-primary/40",
                  )}
                >
                  {t.icon}
                  {t.label}
                  {theme === t.id && <span className="ml-auto h-2 w-2 rounded-full bg-primary" />}
                </button>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Followed topics */}
        <Card>
          <CardContent className="space-y-4 pt-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              <h3 className="font-semibold">Followed topics</h3>
            </div>
            <p className="text-sm text-muted-foreground">Personalise discovery feeds around the topics you care about.</p>
            <div className="flex gap-2">
              <Input
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addTopic()}
                placeholder="Add a topic, e.g. Agentic RAG"
              />
              <Button onClick={addTopic} disabled={!draft.trim() || savingTopics} aria-label="Add topic">
                <Plus className="h-4 w-4" />
              </Button>
            </div>
            <div className="flex flex-wrap gap-2">
              {topics.length === 0 ? (
                <p className="text-xs text-muted-foreground">No topics followed yet.</p>
              ) : (
                topics.map((t) => (
                  <span key={t} className="inline-flex items-center gap-1 rounded-full bg-primary-soft px-3 py-1 text-xs font-medium text-primary">
                    {t}
                    <button onClick={() => persistTopics(topics.filter((x) => x !== t))} className="rounded-full hover:text-destructive" aria-label={`Remove ${t}`}>
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))
              )}
            </div>
          </CardContent>
        </Card>

        {/* System */}
        <Card>
          <CardContent className="space-y-3 pt-5">
            <div className="flex items-center gap-2">
              <Cpu className="h-4 w-4 text-primary" />
              <h3 className="font-semibold">System</h3>
            </div>
            {!info ? (
              <div className="space-y-2">
                <Skeleton className="h-4 w-40" />
                <Skeleton className="h-4 w-56" />
                <Skeleton className="h-4 w-48" />
              </div>
            ) : (
              <dl className="space-y-2 text-sm">
                <Row icon={<Activity className="h-3.5 w-3.5" />} label="Version" value={`v${info.version}`} />
                <Row icon={<Sparkles className="h-3.5 w-3.5" />} label="LLM model" value={info.model} />
                <Row icon={<Database className="h-3.5 w-3.5" />} label="Embeddings" value={info.embedding_model} />
                <Row
                  icon={<ShieldCheck className="h-3.5 w-3.5" />}
                  label="Groq API key"
                  value={info.has_groq_key ? "Configured" : "Missing"}
                  valueClass={info.has_groq_key ? "text-success" : "text-destructive"}
                />
                <div className="flex items-center justify-between gap-2">
                  <dt className="flex items-center gap-1.5 text-muted-foreground"><Bell className="h-3.5 w-3.5" /> MCP tools</dt>
                  <dd>
                    <Badge variant={info.mcp.status === "connected" ? "success" : "secondary"}>{info.mcp.status} · {info.mcp.tools}</Badge>
                  </dd>
                </div>
              </dl>
            )}
          </CardContent>
        </Card>

        {/* About */}
        <Card>
          <CardContent className="space-y-3 pt-5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary" />
              <h3 className="font-semibold">About</h3>
            </div>
            <p className="text-sm text-muted-foreground">
              A LangGraph-powered multi-agent research platform. A Supervisor routes every request to a specialist — Research, Document RAG, Coding or General — for grounded, cited answers.
            </p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Badge variant="secondary">LangGraph</Badge>
              <Badge variant="secondary">Groq LPU</Badge>
              <Badge variant="secondary">FAISS RAG</Badge>
              <Badge variant="secondary">FastAPI</Badge>
              <Badge variant="secondary">React</Badge>
            </div>
            <p className="pt-1 text-xs text-muted-foreground">Multi-Agent AI Research Assistant</p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function Row({ icon, label, value, valueClass }: { icon: React.ReactNode; label: string; value: string; valueClass?: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <dt className="flex items-center gap-1.5 text-muted-foreground">{icon} {label}</dt>
      <dd className={cn("truncate font-medium", valueClass)} title={value}>{value}</dd>
    </div>
  );
}