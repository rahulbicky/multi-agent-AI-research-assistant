import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, BookMarked, Compass, Globe2, Newspaper, Search, Sparkles } from "lucide-react";
import * as React from "react";
import { discoveryApi, indiaApi, systemApi, libraryApi } from "@/lib/api";
import type { PaperItem, QuickStats } from "@/lib/types";
import { formatRelative, uid } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { ChatInput } from "@/components/chat/ChatInput";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";

const FEATURES = [
  { to: "/chat", icon: Sparkles, title: "AI Chat", desc: "Multi-agent answers with live sources", color: "from-violet-500 to-fuchsia-500" },
  { to: "/workspace", icon: Compass, title: "Research Workspace", desc: "8 structured research workflows", color: "from-indigo-500 to-blue-500" },
  { to: "/intelligence", icon: Globe2, title: "AI Intelligence Hub", desc: "Models, breakthroughs, tools & news", color: "from-sky-500 to-cyan-500" },
  { to: "/india", icon: Globe2, title: "India AI Discovery", desc: "Official missions & ecosystem", color: "from-emerald-500 to-teal-500" },
  { to: "/library", icon: BookMarked, title: "Research Library", desc: "Save papers, notes & reports", color: "from-amber-500 to-orange-500" },
];

const STAT_LABELS: Record<keyof QuickStats, string> = {
  saved_papers: "Saved Papers",
  bookmarks: "Bookmarks",
  available_news: "News Stories",
  india_updates: "India Updates",
  india_live_updates: "Live India",
  research_papers: "Research Papers",
  research_reports: "Reports",
  uploaded_documents: "Documents",
};

export default function HomePage() {
  const navigate = useNavigate();
  const { setPageContext } = useFloatingChat();
  const [stats, setStats] = React.useState<QuickStats | null>(null);
  const [highlights, setHighlights] = React.useState<{ tag: string; title: string; url: string; date?: string; to: string }[]>([]);

  React.useEffect(() => {
    setPageContext({
      pageId: "home",
      pageTitle: "Home",
      itemTitle: "AI Research Platform Overview",
      itemType: "workspace",
      itemContent:
        "Homepage featuring the Universal AI Chat composer, Research Workspace (8 workflows), AI Intelligence Hub, India AI Discovery, Research Library, and Research History.",
    });
  }, [setPageContext]);

  React.useEffect(() => {
    systemApi.stats().then(setStats).catch(() => undefined);
    Promise.allSettled([discoveryApi.papers(), discoveryApi.news(), indiaApi.updates()]).then(([pRes, nRes, iRes]) => {
      const cards: { tag: string; title: string; url: string; date?: string; to: string }[] = [];
      const topPaper = pRes.status === "fulfilled" ? (pRes.value.items as PaperItem[])[0] : null;
      if (topPaper) {
        cards.push({
          tag: `📄 ${topPaper.category || "Research Paper"}`,
          title: topPaper.title,
          url: topPaper.url,
          date: topPaper.published_date,
          to: "/intelligence",
        });
      }
      const topNews = nRes.status === "fulfilled" ? (nRes.value.items as any[])[0] : null;
      if (topNews) {
        cards.push({
          tag: `🌍 ${topNews.publisher || "Global AI News"}`,
          title: topNews.headline || topNews.title,
          url: topNews.url,
          date: topNews.published_date,
          to: "/intelligence",
        });
      }
      const topIndia = iRes.status === "fulfilled" ? (iRes.value.items as any[])[0] : null;
      if (topIndia) {
        cards.push({
          tag: `🇮🇳 ${topIndia.publisher || "India AI Update"}`,
          title: topIndia.headline || topIndia.title,
          url: topIndia.url,
          date: topIndia.published_date,
          to: "/india",
        });
      }
      setHighlights(cards);
    });
  }, []);

  return (
    <>
      {/* Page content */}
      <div className="space-y-8 pb-12">
        {/* Hero with Central ChatGPT/Claude-style Immediate Chat Composer */}
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className="relative overflow-hidden rounded-3xl border bg-card/60 px-6 py-10 shadow-card backdrop-blur-xl sm:px-12 sm:py-14"
        >
          <div className="absolute -right-20 -top-20 h-64 w-64 rounded-full bg-primary/20 blur-3xl" />
          <div className="absolute -bottom-24 left-10 h-64 w-64 rounded-full bg-accent/20 blur-3xl" />
          <div className="relative mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border bg-primary-soft px-3 py-1 text-xs font-medium text-primary">
              <Sparkles className="h-3.5 w-3.5" /> LangGraph multi-agent platform
            </span>
            <h1 className="mt-4 text-4xl font-extrabold tracking-tight sm:text-5xl">
              <span className="brand-text">AI Research Assistant</span>
              <br /> starts with a question.
            </h1>
            <p className="mt-3 text-muted-foreground">
              Ask anything, attach PDFs, documents, or images — automatically routed to General, Web Research, Document RAG, or Coding agents.
            </p>
            <div className="mx-auto mt-6 max-w-2xl text-left">
              <HomeComposer />
            </div>
            <div className="mt-4 flex flex-wrap justify-center gap-2 text-xs">
              {[
                "Who is the current Prime Minister of India?",
                "Latest developments in Agentic AI",
                "Explain Transformer architecture",
                "Write a Python binary search program",
              ].map((t) => (
                <button
                  key={t}
                  onClick={() => navigate(`/chat?prompt=${encodeURIComponent(t)}`)}
                  className="rounded-full border bg-background/70 px-3 py-1 text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
        </motion.section>

        {/* Feature cards */}
        <section>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f, i) => (
              <motion.button
                key={f.to}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.05 * i }}
                onClick={() => navigate(f.to)}
                className="group rounded-2xl border bg-card/70 p-5 text-left shadow-card transition-all hover:-translate-y-1 hover:border-primary/40"
              >
                <div className={`mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br ${f.color} text-white shadow-md`}>
                  <f.icon className="h-5 w-5" />
                </div>
                <p className="font-semibold">{f.title}</p>
                <p className="mt-0.5 text-sm text-muted-foreground">{f.desc}</p>
                <span className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-primary opacity-0 transition-opacity group-hover:opacity-100">
                  Open <ArrowRight className="h-3 w-3" />
                </span>
              </motion.button>
            ))}
          </div>
        </section>

        {/* Highlights + stats */}
        <div className="grid gap-6 lg:grid-cols-3">
          <section className="lg:col-span-2">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-lg font-semibold">
                <Newspaper className="h-5 w-5 text-primary" /> Today's AI Highlights
              </h2>
              <Button variant="ghost" size="sm" onClick={() => navigate("/intelligence")}>
                View all <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </div>
            <div className="grid gap-4 sm:grid-cols-3">
              {highlights.length === 0
                ? Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-40 rounded-2xl" />)
                : highlights.map((h) => (
                    <button
                      key={h.url || h.title}
                      onClick={() => (h.url ? window.open(h.url, "_blank") : navigate(h.to))}
                      className="rounded-2xl border bg-card/70 p-4 text-left shadow-card transition-all hover:-translate-y-0.5 hover:border-primary/40"
                    >
                      <span className="rounded-full bg-primary-soft px-2 py-0.5 text-[10px] font-medium text-primary">{h.tag}</span>
                      <p className="mt-2 line-clamp-3 text-sm font-medium">{h.title}</p>
                      <p className="mt-2 text-[11px] text-muted-foreground">{formatRelative(h.date)}</p>
                    </button>
                  ))}
            </div>
          </section>

          <section className="rounded-2xl border bg-card/70 p-5 shadow-card">
            <h2 className="mb-3 text-lg font-semibold">Platform Stats</h2>
            <div className="grid grid-cols-2 gap-3">
              {(Object.keys(STAT_LABELS) as (keyof QuickStats)[]).map((k) => (
                <div key={k} className="rounded-xl bg-muted/50 p-3">
                  <p className="text-xl font-bold text-primary">{stats ? stats[k] : "–"}</p>
                  <p className="text-[11px] text-muted-foreground">{STAT_LABELS[k]}</p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </>
  );
}

function HomeComposer() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const threadRef = React.useRef<string | null>(null);

  const ensureThread = async (): Promise<string | null> => {
    if (!threadRef.current) threadRef.current = uid("t");
    return threadRef.current;
  };

  const onUpload = async (file: File, onProgress: (pct: number) => void) => {
    const id = await ensureThread();
    if (!id) return { ok: false, error: "No conversation" };
    const res = await libraryApi.uploadWithProgress(file, id, onProgress);
    if (!res.ok) toast({ title: "Upload failed", description: res.error || file.name, variant: "error" });
    return { ok: res.ok, error: res.error };
  };

  const onSend = (text: string) => {
    const id = threadRef.current;
    const target = text.trim() || "Discuss the attached file(s).";
    navigate(id ? `/chat/${id}?prompt=${encodeURIComponent(target)}` : `/chat?prompt=${encodeURIComponent(target)}`);
  };

  return (
    <ChatInput
      onSend={onSend}
      onUpload={onUpload}
      onStop={() => undefined}
      streaming={false}
      placeholder="Ask anything, or attach PDFs, docs, or images to start researching…"
      autoFocus={false}
    />
  );
}
