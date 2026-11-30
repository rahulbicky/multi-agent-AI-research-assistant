import * as React from "react";
import { useNavigate } from "react-router-dom";
import { BookMarked, Download, FileText, MessageSquare, NotebookPen, Plus, Search, Trash2, Upload } from "lucide-react";
import { libraryApi } from "@/lib/api";
import type { LibraryItem, ResearchNote, ResearchReport } from "@/lib/types";
import { downloadText, formatRelative } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { useFloatingChat } from "@/store/floatingChat";
import { PageHeader } from "@/components/common/PageHeader";
import { Tabs } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";

type TabId = "papers" | "documents" | "reports" | "notes" | "bookmarks";

export default function LibraryPage() {
  const navigate = useNavigate();
  const { toast } = useUI();
  const [tab, setTab] = React.useState<TabId>("papers");
  const [q, setQ] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [papers, setPapers] = React.useState<LibraryItem[]>([]);
  const [bookmarks, setBookmarks] = React.useState<LibraryItem[]>([]);
  const [reports, setReports] = React.useState<ResearchReport[]>([]);
  const [notes, setNotes] = React.useState<ResearchNote[]>([]);
  const [documents, setDocuments] = React.useState<any[]>([]);
  const fileRef = React.useRef<HTMLInputElement>(null);

  const [noteDialog, setNoteDialog] = React.useState(false);
  const [editingNote, setEditingNote] = React.useState<LibraryItem | null>(null);
  const [noteText, setNoteText] = React.useState("");
  const [newNote, setNewNote] = React.useState({ title: "", content: "" });
  const { setPageContext } = useFloatingChat();

  React.useEffect(() => {
    const topPaper = papers[0];
    const topReport = reports[0];
    setPageContext({
      pageId: "research_library",
      pageTitle: "Research Library",
      itemTitle:
        tab === "reports" && topReport
          ? topReport.title
          : topPaper?.title || `Research Library (${tab})`,
      itemType: tab,
      itemContent:
        tab === "reports" && topReport
          ? topReport.content?.slice(0, 2500)
          : `${papers.length} saved papers, ${documents.length} uploaded docs, ${reports.length} reports, ${notes.length} notes.`,
    });
  }, [tab, papers, reports, documents, notes, setPageContext]);

  const load = React.useCallback(async () => {
    setLoading(true);
    try {
      const [p, b, r, n, d] = await Promise.all([
        libraryApi.items("paper", q),
        libraryApi.items("bookmarks", q),
        libraryApi.reports(),
        libraryApi.notes(),
        libraryApi.documents(),
      ]);
      setPapers(p.items);
      setBookmarks(b.items);
      setReports(r.reports);
      setNotes(n.notes);
      setDocuments(d.documents);
    } catch {
      toast({ title: "Could not load library", variant: "error" });
    } finally {
      setLoading(false);
    }
  }, [q, toast]);

  React.useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load]);

  const removeItem = async (id: string) => {
    await libraryApi.removeItem(id);
    toast({ title: "Removed from library", variant: "success" });
    load();
  };

  const saveNote = async (lib: LibraryItem) => {
    await libraryApi.updateNote(lib.lib_id, noteText);
    setNoteDialog(false);
    toast({ title: "Note saved", variant: "success" });
    load();
  };

  const createNote = async () => {
    if (!newNote.title.trim() || !newNote.content.trim()) return;
    await libraryApi.saveNote(newNote);
    setNewNote({ title: "", content: "" });
    toast({ title: "Research note created", variant: "success" });
    load();
  };

  const onUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    toast({ title: "Indexing document…", variant: "default" });
    try {
      const res = await libraryApi.upload(file, "uploads");
      if (res.ok) toast({ title: "Document indexed", description: file.name, variant: "success" });
      else toast({ title: "Upload failed", description: res.error, variant: "error" });
      load();
    } catch (err) {
      toast({ title: "Upload failed", description: String(err), variant: "error" });
    } finally {
      e.target.value = "";
    }
  };

  const renderItem = (item: LibraryItem) => (
    <div key={item.lib_id} className="rounded-2xl border bg-card/70 p-4 shadow-card">
      <div className="mb-1 flex items-center gap-2">
        {item.category && <Badge>{item.category}</Badge>}
        {item.published_date && <span className="text-[11px] text-muted-foreground">{formatRelative(item.published_date)}</span>}
      </div>
      <a href={item.url} target="_blank" rel="noopener noreferrer" className="font-semibold hover:text-primary">{item.title}</a>
      {item.summary && <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{item.summary}</p>}
      {item.notes && <p className="mt-2 rounded-lg bg-muted/50 p-2 text-xs text-muted-foreground">📝 {item.notes}</p>}
      <div className="mt-3 flex items-center gap-1">
        <button onClick={() => navigate(`/chat?prompt=${encodeURIComponent(`Discuss: ${item.title} (${item.url})`)}`)} className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground">
          <MessageSquare className="h-3.5 w-3.5" /> Discuss
        </button>
        <button onClick={() => { setEditingNote(item); setNoteText(item.notes || ""); setNoteDialog(true); }} className="rounded-md px-2 py-1 text-xs text-muted-foreground hover:text-foreground">
          📝 Note
        </button>
        <Button variant="ghost" size="sm" className="ml-auto text-muted-foreground hover:text-destructive" onClick={() => removeItem(item.lib_id)}>
          <Trash2 className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );

  return (
    <div>
      <PageHeader
        title="Research Library"
        subtitle="Save papers, responses, reports and notes — organized and searchable"
        icon={<BookMarked className="h-5 w-5" />}
        actions={
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search saved…" className="w-56 pl-8" />
          </div>
        }
      />

      <Tabs
        active={tab}
        onChange={(id) => setTab(id as TabId)}
        items={[
          { id: "papers", label: "Papers", count: papers.length },
          { id: "documents", label: "Documents", count: documents.length },
          { id: "reports", label: "Reports", count: reports.length },
          { id: "notes", label: "Notes", count: notes.length },
          { id: "bookmarks", label: "Bookmarks", count: bookmarks.length },
        ]}
        className="mb-5"
      />

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-40 rounded-2xl" />)}</div>
      ) : (
        <>
          {tab === "papers" && (
            papers.length === 0 ? <EmptyState icon={<BookMarked className="h-6 w-6" />} title="No saved papers" description="Save papers from the Intelligence Hub." /> :
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{papers.map(renderItem)}</div>
          )}

          {tab === "bookmarks" && (
            bookmarks.length === 0 ? <EmptyState icon={<BookMarked className="h-6 w-6" />} title="No bookmarks" description="Bookmark news, models and repos from the hub." /> :
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{bookmarks.map(renderItem)}</div>
          )}

          {tab === "documents" && (
            <div className="space-y-4">
              <input ref={fileRef} type="file" className="hidden" accept=".pdf,.docx,.txt,.md,.markdown" onChange={onUpload} />
              <Button onClick={() => fileRef.current?.click()}><Upload className="h-4 w-4" /> Upload document</Button>
              {documents.length === 0 ? <EmptyState icon={<FileText className="h-6 w-6" />} title="No documents yet" description="Upload PDFs, DOCX, TXT or Markdown to enable RAG answers." /> :
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {documents.map((d, i) => (
                    <div key={i} className="flex items-center gap-3 rounded-xl border bg-card/70 p-3">
                      <FileText className="h-5 w-5 text-primary" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{d.filename || d.doc_name || "Document"}</p>
                        <p className="text-[11px] text-muted-foreground">{d.chunks || d.non_empty_pages || ""} chunks</p>
                      </div>
                      <button onClick={() => navigate(`/chat?prompt=${encodeURIComponent(`Answer using the uploaded document: ${d.filename || ""}`)}`)} className="rounded-md p-1.5 text-muted-foreground hover:text-primary" aria-label="Ask RAG">
                        <MessageSquare className="h-4 w-4" />
                      </button>
                    </div>
                  ))}
                </div>}
            </div>
          )}

          {tab === "reports" && (
            reports.length === 0 ? <EmptyState icon={<FileText className="h-6 w-6" />} title="No reports" description="Run a workspace tool to generate reports." /> :
              <div className="space-y-3">
                {reports.map((r) => (
                  <div key={r.report_id} className="rounded-xl border bg-card/70 p-4">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-primary" />
                      <p className="flex-1 font-medium">{r.title}</p>
                      <Badge>{r.report_type}</Badge>
                      <Button variant="ghost" size="icon" onClick={() => downloadText(`${r.report_id}.md`, r.content, "text/markdown")} aria-label="Download"><Download className="h-4 w-4" /></Button>
                      <Button variant="ghost" size="icon" onClick={async () => { await libraryApi.deleteReport(r.report_id); toast({ title: "Report deleted", variant: "success" }); load(); }} aria-label="Delete"><Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" /></Button>
                    </div>
                    <p className="mt-1 text-[11px] text-muted-foreground">{formatRelative(r.created_at)}</p>
                  </div>
                ))}
              </div>
          )}

          {tab === "notes" && (
            <div className="grid gap-6 lg:grid-cols-[360px_1fr]">
              <div className="rounded-2xl border bg-card/70 p-4 shadow-card">
                <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><NotebookPen className="h-4 w-4 text-primary" /> New Note</h3>
                <div className="space-y-2">
                  <Input value={newNote.title} onChange={(e) => setNewNote((n) => ({ ...n, title: e.target.value }))} placeholder="Note title" />
                  <Textarea value={newNote.content} onChange={(e) => setNewNote((n) => ({ ...n, content: e.target.value }))} placeholder="Write your research note…" className="min-h-[140px]" />
                  <Button onClick={createNote} className="w-full"><Plus className="h-4 w-4" /> Save note</Button>
                </div>
              </div>
              <div className="space-y-3">
                {notes.length === 0 ? <EmptyState icon={<NotebookPen className="h-6 w-6" />} title="No notes yet" /> :
                  notes.map((n) => (
                    <div key={n.note_id} className="rounded-xl border bg-card/70 p-4">
                      <div className="flex items-center gap-2">
                        <p className="flex-1 font-medium">{n.title}</p>
                        <Button variant="ghost" size="icon" onClick={async () => { await libraryApi.deleteNote(n.note_id); toast({ title: "Note deleted", variant: "success" }); load(); }} aria-label="Delete"><Trash2 className="h-4 w-4 text-muted-foreground hover:text-destructive" /></Button>
                      </div>
                      <p className="mt-1 whitespace-pre-wrap text-sm text-muted-foreground">{n.content}</p>
                      <p className="mt-2 text-[11px] text-muted-foreground">{formatRelative(n.updated_at)}</p>
                    </div>
                  ))}
              </div>
            </div>
          )}
        </>
      )}

      <Dialog open={noteDialog} onClose={() => setNoteDialog(false)} title="Edit note">
        <Textarea value={noteText} onChange={(e) => setNoteText(e.target.value)} className="min-h-[160px]" />
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setNoteDialog(false)}>Cancel</Button>
          <Button onClick={() => editingNote && saveNote(editingNote)}>Save note</Button>
        </div>
      </Dialog>
    </div>
  );
}