import * as React from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Bold, Code, Download, ExternalLink, Folder, Heading2, Italic, Link2,
  List, NotebookPen, Pin, Plus, Quote, Search, Sparkles, Trash2,
} from "lucide-react";
import { libraryApi } from "@/lib/api";
import type { ResearchNote } from "@/lib/types";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { formatRelative } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Spinner } from "@/components/ui/spinner";

const DEFAULT_FOLDERS = ["All", "General", "Literature", "Experiments", "Ideas"];

export default function NotebookPage() {
  const { toast } = useUI();
  const { setPageContext } = useFloatingChat();
  const [notes, setNotes] = React.useState<ResearchNote[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [selectedId, setSelectedId] = React.useState<string | null>(null);
  const [search, setSearch] = React.useState("");
  const [folderFilter, setFolderFilter] = React.useState("All");
  const [viewMode, setViewMode] = React.useState<"edit" | "split" | "preview">("split");

  // Active editor state
  const [title, setTitle] = React.useState("");
  const [content, setContent] = React.useState("");
  const [folder, setFolder] = React.useState("General");
  const [tags, setTags] = React.useState("");
  const [linkedUrl, setLinkedUrl] = React.useState("");
  const [linkedSourceTitle, setLinkedSourceTitle] = React.useState("");
  const [pinned, setPinned] = React.useState(false);
  const [saveStatus, setSaveStatus] = React.useState<"idle" | "saving" | "saved">("idle");

  // AI note assistant state
  const [aiQuestion, setAiQuestion] = React.useState("");
  const [aiAnswer, setAiAnswer] = React.useState("");
  const [aiLoading, setAiLoading] = React.useState(false);

  const editorRef = React.useRef<HTMLTextAreaElement | null>(null);
  const skipAutoSaveRef = React.useRef(true);

  const loadNotes = React.useCallback(async (selectId?: string | null) => {
    try {
      const res = await libraryApi.notes({
        q: search,
        folder: folderFilter === "All" ? "" : folderFilter,
      });
      setNotes(res.notes);
      const target = (selectId && res.notes.find((n) => n.note_id === selectId))
        || (selectedId && res.notes.find((n) => n.note_id === selectedId))
        || res.notes[0]
        || null;
      if (target) {
        selectNote(target);
      } else {
        setSelectedId(null);
      }
    } catch (err: any) {
      toast({ title: "Failed to load notes", description: err.message, variant: "error" });
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search, folderFilter]);

  const selectNote = (n: ResearchNote) => {
    skipAutoSaveRef.current = true;
    setSelectedId(n.note_id);
    setTitle(n.title);
    setContent(n.content);
    setFolder(n.folder || "General");
    setTags(n.tags || "");
    setLinkedUrl(n.linked_url || "");
    setLinkedSourceTitle(n.linked_source_title || "");
    setPinned(Boolean(n.pinned));
    setSaveStatus("idle");
    setAiAnswer("");
  };

  React.useEffect(() => {
    void loadNotes();
  }, [loadNotes]);

  React.useEffect(() => {
    setPageContext({
      pageId: "notebook",
      pageTitle: "Research Notebook",
      itemTitle: title || undefined,
      itemType: "note",
      itemUrl: linkedUrl || undefined,
      itemContent: content.slice(0, 3500) || undefined,
    });
  }, [title, content, linkedUrl, setPageContext]);

  const persistNote = React.useCallback(async (overridePinned?: boolean) => {
    if (!title.trim() && !content.trim()) return;
    setSaveStatus("saving");
    try {
      const res = await libraryApi.saveNote({
        note_id: selectedId || undefined,
        title: title.trim() || "Untitled Note",
        content,
        folder: folder.trim() || "General",
        tags,
        linked_url: linkedUrl,
        linked_source_title: linkedSourceTitle,
        pinned: overridePinned ?? pinned,
      });
      if (!selectedId) setSelectedId(res.note_id);
      setSaveStatus("saved");
      const list = await libraryApi.notes({ q: search, folder: folderFilter === "All" ? "" : folderFilter });
      setNotes(list.notes);
    } catch (err: any) {
      setSaveStatus("idle");
      toast({ title: "Save failed", description: err.message, variant: "error" });
    }
  }, [selectedId, title, content, folder, tags, linkedUrl, linkedSourceTitle, pinned, search, folderFilter, toast]);

  // Debounced auto-save (800ms) for existing or active notes
  React.useEffect(() => {
    if (skipAutoSaveRef.current) {
      skipAutoSaveRef.current = false;
      return;
    }
    if (!selectedId) return;
    setSaveStatus("saving");
    const timer = setTimeout(() => {
      void persistNote();
    }, 800);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, content, folder, tags, linkedUrl, linkedSourceTitle]);

  const createNewNote = async () => {
    try {
      const res = await libraryApi.saveNote({
        title: "Untitled Research Note",
        content: "## Key Observations\n\n- ",
        folder: folderFilter === "All" ? "General" : folderFilter,
      });
      await loadNotes(res.note_id);
      toast({ title: "New note created", variant: "success" });
    } catch (err: any) {
      toast({ title: "Failed to create note", description: err.message, variant: "error" });
    }
  };

  const removeNote = async (noteId: string) => {
    try {
      await libraryApi.deleteNote(noteId);
      toast({ title: "Note deleted", variant: "success" });
      await loadNotes(null);
    } catch (err: any) {
      toast({ title: "Delete failed", description: err.message, variant: "error" });
    }
  };

  const insertFormat = (prefix: string, suffix = "", placeholder = "text") => {
    const el = editorRef.current;
    if (!el) return;
    const start = el.selectionStart ?? 0;
    const end = el.selectionEnd ?? 0;
    const sel = content.slice(start, end) || placeholder;
    const updated = content.slice(0, start) + prefix + sel + suffix + content.slice(end);
    setContent(updated);
    setTimeout(() => {
      el.focus();
      el.setSelectionRange(start + prefix.length, start + prefix.length + sel.length);
    }, 0);
  };

  const runNoteAi = async (action: "summarize" | "qa") => {
    if (!selectedId) return;
    if (action === "qa" && !aiQuestion.trim()) return;
    setAiLoading(true);
    try {
      await persistNote();
      const res = await libraryApi.noteAi(selectedId, { action, question: aiQuestion });
      setAiAnswer(res.answer);
    } catch (err: any) {
      toast({ title: "AI Note Assistant error", description: err.message, variant: "error" });
    } finally {
      setAiLoading(false);
    }
  };

  const folders = React.useMemo(() => {
    const set = new Set(DEFAULT_FOLDERS);
    notes.forEach((n) => { if (n.folder) set.add(n.folder); });
    return Array.from(set);
  }, [notes]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <NotebookPen className="h-5 w-5" />
        </div>
        <div className="flex-1">
          <h2 className="text-lg font-semibold">Research Notebook</h2>
          <p className="text-xs text-muted-foreground">Rich markdown notes with folders, tags, source linking, auto-save, AI Q&amp;A, and .PDF/.DOCX/.MD export</p>
        </div>
        <Button onClick={createNewNote}><Plus className="h-4 w-4" /> New Note</Button>
      </div>

      <div className="grid gap-5 lg:grid-cols-[300px_1fr]">
        {/* Left panel: search, folders, notes list */}
        <div className="space-y-3 rounded-2xl border bg-card/70 p-3.5 shadow-card">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search notes & tags…" className="pl-9" />
          </div>
          <div className="flex flex-wrap gap-1.5">
            {folders.map((f) => (
              <button
                key={f}
                type="button"
                onClick={() => setFolderFilter(f)}
                className={`flex items-center gap-1 rounded-full px-2.5 py-1 text-xs transition ${
                  folderFilter === f ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground hover:text-foreground"
                }`}
              >
                <Folder className="h-3 w-3" /> {f}
              </button>
            ))}
          </div>

          {loading ? (
            <div className="flex justify-center py-8"><Spinner /></div>
          ) : notes.length === 0 ? (
            <EmptyState icon={<NotebookPen className="h-5 w-5" />} title="No notes yet" description="Create a note or highlight AI text to save." />
          ) : (
            <div className="max-h-[560px] space-y-2 overflow-y-auto pr-1">
              {notes.map((n) => (
                <button
                  key={n.note_id}
                  type="button"
                  onClick={() => selectNote(n)}
                  className={`w-full rounded-xl border p-3 text-left transition ${
                    selectedId === n.note_id ? "border-primary bg-primary/5" : "bg-background/60 hover:bg-muted/50"
                  }`}
                >
                  <div className="flex items-center gap-1.5">
                    {n.pinned && <Pin className="h-3.5 w-3.5 shrink-0 text-primary" />}
                    <p className="flex-1 truncate text-sm font-medium">{n.title}</p>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-muted-foreground">{n.content}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-muted-foreground">
                    <Badge variant="outline" className="text-[10px]">{n.folder || "General"}</Badge>
                    <span>{formatRelative(n.updated_at)}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Right panel: rich editor + metadata + AI assistant */}
        {!selectedId ? (
          <div className="flex items-center justify-center rounded-2xl border bg-card/60 p-10">
            <EmptyState icon={<NotebookPen className="h-7 w-7" />} title="Select or create a note" description="Click 'New Note' to start organizing your research." />
          </div>
        ) : (
          <div className="space-y-4 rounded-2xl border bg-card/70 p-4 shadow-card">
            {/* Title + Actions */}
            <div className="flex flex-wrap items-center gap-2">
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Note title…"
                className="flex-1 text-base font-semibold"
              />
              <span className="text-xs text-muted-foreground">
                {saveStatus === "saving" ? "Saving…" : saveStatus === "saved" ? "Saved" : ""}
              </span>
              <Button
                variant={pinned ? "default" : "outline"}
                size="sm"
                onClick={() => {
                  const next = !pinned;
                  setPinned(next);
                  void persistNote(next);
                }}
                title={pinned ? "Unpin note" : "Pin note"}
              >
                <Pin className="h-3.5 w-3.5" /> {pinned ? "Pinned" : "Pin"}
              </Button>
              <Button variant="outline" size="sm" onClick={() => void persistNote()}>Save</Button>
              <Button variant="outline" size="sm" onClick={() => void libraryApi.downloadNote(selectedId, "md")}>
                <Download className="h-3.5 w-3.5" /> .MD
              </Button>
              <Button variant="outline" size="sm" onClick={() => void libraryApi.downloadNote(selectedId, "pdf")}>
                <Download className="h-3.5 w-3.5" /> .PDF
              </Button>
              <Button variant="outline" size="sm" onClick={() => void libraryApi.downloadNote(selectedId, "docx")}>
                <Download className="h-3.5 w-3.5" /> .DOCX
              </Button>
              <Button variant="ghost" size="icon" onClick={() => void removeNote(selectedId)} aria-label="Delete note">
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </div>

            {/* Folder, Tags, Source Citation Link */}
            <div className="grid gap-2 sm:grid-cols-4">
              <Input value={folder} onChange={(e) => setFolder(e.target.value)} placeholder="Folder" />
              <Input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags (rag, llm)" />
              <Input value={linkedSourceTitle} onChange={(e) => setLinkedSourceTitle(e.target.value)} placeholder="Source title / paper" />
              <div className="flex gap-1">
                <Input value={linkedUrl} onChange={(e) => setLinkedUrl(e.target.value)} placeholder="Source URL" />
                {linkedUrl && (
                  <a href={linkedUrl} target="_blank" rel="noreferrer" className="inline-flex items-center rounded-xl border px-2.5 hover:bg-muted" title="Open source">
                    <ExternalLink className="h-4 w-4" />
                  </a>
                )}
              </div>
            </div>

            {/* Formatting Toolbar + View Switcher */}
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border bg-muted/40 px-2 py-1.5">
              <div className="flex flex-wrap items-center gap-1">
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("**", "**", "bold")} title="Bold"><Bold className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("*", "*", "italic")} title="Italic"><Italic className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("## ", "", "Heading")} title="Heading"><Heading2 className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("- ", "", "list item")} title="Bullet list"><List className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("> ", "", "quote")} title="Quote"><Quote className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("```\n", "\n```", "code")} title="Code block"><Code className="h-4 w-4" /></Button>
                <Button type="button" variant="ghost" size="icon" onClick={() => insertFormat("[", "](https://)", "citation")} title="Link citation"><Link2 className="h-4 w-4" /></Button>
              </div>
              <div className="flex gap-1">
                {(["edit", "split", "preview"] as const).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setViewMode(m)}
                    className={`rounded-lg px-2.5 py-1 text-xs capitalize ${
                      viewMode === m ? "bg-background font-medium shadow-sm" : "text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {m}
                  </button>
                ))}
              </div>
            </div>

            {/* Editor / Preview */}
            <div className={`grid gap-4 ${viewMode === "split" ? "md:grid-cols-2" : "grid-cols-1"}`}>
              {viewMode !== "preview" && (
                <Textarea
                  ref={editorRef}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  className="min-h-[300px] font-mono text-sm"
                  placeholder="Write your research notes in Markdown…"
                />
              )}
              {viewMode !== "edit" && (
                <div className="prose prose-sm dark:prose-invert max-w-none min-h-[300px] rounded-xl border bg-background/60 p-4 overflow-y-auto">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{content || "*Nothing to preview yet.*"}</ReactMarkdown>
                </div>
              )}
            </div>

            {/* AI Note Summarization & Q&A */}
            <div className="rounded-xl border bg-muted/30 p-3 space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <Sparkles className="h-4 w-4 text-primary" />
                <span className="text-xs font-semibold">AI Note Assistant</span>
                <Button size="sm" variant="outline" onClick={() => void runNoteAi("summarize")} disabled={aiLoading}>
                  Summarize Note
                </Button>
                <div className="flex flex-1 gap-2 min-w-[220px]">
                  <Input
                    value={aiQuestion}
                    onChange={(e) => setAiQuestion(e.target.value)}
                    placeholder="Ask a question about this note…"
                    onKeyDown={(e) => { if (e.key === "Enter") void runNoteAi("qa"); }}
                  />
                  <Button size="sm" onClick={() => void runNoteAi("qa")} disabled={aiLoading || !aiQuestion.trim()}>
                    Ask
                  </Button>
                </div>
              </div>
              {aiLoading && <div className="flex items-center gap-2 text-xs text-muted-foreground"><Spinner /> Thinking…</div>}
              {aiAnswer && (
                <div className="prose prose-sm dark:prose-invert max-w-none rounded-lg border bg-background p-3">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{aiAnswer}</ReactMarkdown>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
