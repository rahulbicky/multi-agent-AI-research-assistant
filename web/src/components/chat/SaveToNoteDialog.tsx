import * as React from "react";
import { BookPlus, NotebookPen } from "lucide-react";
import { libraryApi } from "@/lib/api";
import type { ResearchNote } from "@/lib/types";
import { useUI } from "@/store/ui";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";

interface Props {
  open: boolean;
  onClose: () => void;
  selectedText: string;
  sourceTitle?: string;
  sourceUrl?: string;
}

export function SaveToNoteDialog({ open, onClose, selectedText, sourceTitle = "", sourceUrl = "" }: Props) {
  const { toast } = useUI();
  const [mode, setMode] = React.useState<"new" | "existing">("new");
  const [notes, setNotes] = React.useState<ResearchNote[]>([]);
  const [targetNoteId, setTargetNoteId] = React.useState("");
  const [title, setTitle] = React.useState("");
  const [folder, setFolder] = React.useState("Literature");
  const [tags, setTags] = React.useState("");
  const [content, setContent] = React.useState(selectedText);
  const [saving, setSaving] = React.useState(false);

  React.useEffect(() => {
    if (!open) return;
    setContent(selectedText);
    setTitle(sourceTitle ? `Excerpt: ${sourceTitle.slice(0, 50)}` : `Research Note (${new Date().toLocaleDateString()})`);
    libraryApi.notes().then((r) => {
      setNotes(r.notes);
      if (r.notes.length > 0 && !targetNoteId) setTargetNoteId(r.notes[0].note_id);
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, selectedText, sourceTitle]);

  const handleSave = async () => {
    if (!content.trim()) return;
    setSaving(true);
    try {
      if (mode === "existing" && targetNoteId) {
        await libraryApi.appendNote(targetNoteId, {
          snippet: content.trim(),
          source_url: sourceUrl,
          source_title: sourceTitle,
        });
        toast({ title: "Appended to existing note", variant: "success" });
      } else {
        await libraryApi.saveNote({
          title: title.trim() || "Untitled Note",
          content: content.trim(),
          folder: folder.trim() || "General",
          tags: tags.trim(),
          linked_url: sourceUrl,
          linked_source_title: sourceTitle,
        });
        toast({ title: "Saved to Research Notebook", variant: "success" });
      }
      onClose();
    } catch (err: any) {
      toast({ title: "Could not save note", description: err.message, variant: "error" });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} title="Save Selection to Research Notebook">
      <div className="space-y-3">
        <div className="flex gap-2">
          <Button
            type="button"
            size="sm"
            variant={mode === "new" ? "default" : "outline"}
            onClick={() => setMode("new")}
          >
            <NotebookPen className="h-3.5 w-3.5" /> New Note
          </Button>
          <Button
            type="button"
            size="sm"
            variant={mode === "existing" ? "default" : "outline"}
            disabled={notes.length === 0}
            onClick={() => setMode("existing")}
          >
            <BookPlus className="h-3.5 w-3.5" /> Append to Existing ({notes.length})
          </Button>
        </div>

        {mode === "new" ? (
          <>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Note title" />
            <div className="grid grid-cols-2 gap-2">
              <Input value={folder} onChange={(e) => setFolder(e.target.value)} placeholder="Folder (e.g. Literature)" />
              <Input value={tags} onChange={(e) => setTags(e.target.value)} placeholder="Tags (comma-separated)" />
            </div>
          </>
        ) : (
          <select
            value={targetNoteId}
            onChange={(e) => setTargetNoteId(e.target.value)}
            className="w-full rounded-xl border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
          >
            {notes.map((n) => (
              <option key={n.note_id} value={n.note_id}>
                [{n.folder || "General"}] {n.title}
              </option>
            ))}
          </select>
        )}

        <Textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          className="min-h-[130px] text-sm"
          placeholder="Selected excerpt..."
        />

        {(sourceTitle || sourceUrl) && (
          <p className="truncate text-xs text-muted-foreground">
            Linked source: {sourceTitle || sourceUrl}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={handleSave} disabled={saving || !content.trim()}>
            {saving ? "Saving…" : mode === "existing" ? "Append to Note" : "Create Note"}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
