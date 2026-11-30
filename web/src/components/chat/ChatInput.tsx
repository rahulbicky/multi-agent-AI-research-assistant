import * as React from "react";
import {
  Archive,
  ArrowUp,
  Check,
  Code,
  FileSpreadsheet,
  FileText,
  Image as ImageIcon,
  Loader2,
  Paperclip,
  Presentation,
  RotateCw,
  Square,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useUI } from "@/store/ui";

const MAX_BYTES = 50 * 1024 * 1024;
const MAX_IMAGE_BYTES = 20 * 1024 * 1024;
const IMAGE_EXTS = ["jpg", "jpeg", "png", "webp", "bmp", "gif", "tif", "tiff"];

type Status = "uploading" | "done" | "error";
interface Attachment {
  id: string;
  file: File;
  name: string;
  size: number;
  previewUrl?: string;
  status: Status;
  progress: number;
  error?: string;
}

export interface UploadResult {
  ok: boolean;
  error?: string;
}

type UploadFn = (file: File, onProgress: (percent: number) => void) => Promise<UploadResult>;

const CATEGORIES: { label: string; icon: React.ReactNode; accept: string }[] = [
  { label: "Documents", icon: <FileText className="h-4 w-4" />, accept: ".pdf,.docx,.doc,.txt,.md,.markdown" },
  { label: "Images", icon: <ImageIcon className="h-4 w-4" />, accept: ".jpg,.jpeg,.png,.webp,.bmp,.gif,.tif,.tiff" },
  { label: "Spreadsheets", icon: <FileSpreadsheet className="h-4 w-4" />, accept: ".csv,.xlsx,.xls" },
  { label: "Presentations", icon: <Presentation className="h-4 w-4" />, accept: ".pptx,.ppt" },
  { label: "Code & Data", icon: <Code className="h-4 w-4" />, accept: ".json,.py,.ipynb,.html,.xml,.sql,.js,.ts,.java,.c,.cpp,.go,.rs,.yaml,.yml,.log" },
  { label: "Archives", icon: <Archive className="h-4 w-4" />, accept: ".zip" },
];

function extOf(name: string) {
  const parts = name.split(".");
  return parts.length > 1 ? parts[parts.length - 1].toLowerCase() : "";
}
function isImage(file: File) {
  return file.type.startsWith("image/") || IMAGE_EXTS.includes(extOf(file.name));
}
function fmtSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function ChatInput({
  onSend,
  onStop,
  streaming,
  onUpload,
  placeholder = "Ask anything, or start a research task…",
  autoFocus,
}: {
  onSend: (text: string) => void;
  onStop: () => void;
  streaming: boolean;
  onUpload?: UploadFn;
  placeholder?: string;
  autoFocus?: boolean;
}) {
  const { toast } = useUI();
  const [value, setValue] = React.useState("");
  const [attachments, setAttachments] = React.useState<Attachment[]>([]);
  const [dragging, setDragging] = React.useState(false);
  const [menuOpen, setMenuOpen] = React.useState(false);
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);
  const fileRef = React.useRef<HTMLInputElement>(null);
  const acceptRef = React.useRef<string>("*/*");

  React.useLayoutEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  const patch = (id: string, p: Partial<Attachment>) =>
    setAttachments((prev) => prev.map((a) => (a.id === id ? { ...a, ...p } : a)));

  const runUpload = React.useCallback(
    async (att: Attachment) => {
      if (!onUpload) {
        patch(att.id, { status: "done", progress: 100 });
        return;
      }
      patch(att.id, { status: "uploading", progress: 0, error: undefined });
      try {
        const res = await onUpload(att.file, (pct) => patch(att.id, { progress: pct }));
        if (res.ok) patch(att.id, { status: "done", progress: 100 });
        else patch(att.id, { status: "error", error: res.error || "Upload failed" });
      } catch (err) {
        patch(att.id, { status: "error", error: String(err) });
      }
    },
    [onUpload],
  );

  const addFiles = (files: FileList | File[]) => {
    const list = Array.from(files);
    const next: Attachment[] = [];
    for (const file of list) {
      const image = isImage(file);
      const limit = image ? MAX_IMAGE_BYTES : MAX_BYTES;
      if (file.size > limit) {
        toast({ title: `Skipped ${file.name}`, description: `Exceeds ${fmtSize(limit)} limit`, variant: "error" });
        continue;
      }
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      next.push({
        id,
        file,
        name: file.name,
        size: file.size,
        previewUrl: image ? URL.createObjectURL(file) : undefined,
        status: "uploading",
        progress: 0,
      });
    }
    if (next.length) {
      setAttachments((prev) => [...prev, ...next]);
      next.forEach((a) => void runUpload(a));
    }
    setMenuOpen(false);
    if (fileRef.current) fileRef.current.value = "";
  };

  const removeAttachment = (id: string) => {
    setAttachments((prev) => {
      const target = prev.find((a) => a.id === id);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((a) => a.id !== id);
    });
  };

  const openPicker = (accept: string) => {
    acceptRef.current = accept;
    setMenuOpen(false);
    // Defer so the accept attribute is applied before the dialog opens.
    setTimeout(() => fileRef.current?.click(), 0);
  };

  const submit = () => {
    if (streaming) return;
    const text = value.trim();
    if (attachments.some((a) => a.status === "uploading")) {
      toast({ title: "Please wait for uploads to finish", variant: "default" });
      return;
    }
    if (attachments.some((a) => a.status === "error")) {
      toast({ title: "Remove or retry the failed attachment first", variant: "error" });
      return;
    }
    if (!text && attachments.length === 0) return;
    const suffix = attachments.length ? `${text ? "\n\n" : ""}📎 Attached: ${attachments.map((a) => a.name).join(", ")}` : "";
    onSend(text + suffix);
    setValue("");
    attachments.forEach((a) => a.previewUrl && URL.revokeObjectURL(a.previewUrl));
    setAttachments([]);
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files?.length) addFiles(e.dataTransfer.files);
  };

  return (
    <div
      className={cn(
        "relative rounded-2xl border bg-card/80 p-2 shadow-card backdrop-blur-xl focus-within:ring-2 focus-within:ring-ring",
        dragging && "ring-2 ring-primary",
      )}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
    >
      {dragging && (
        <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center rounded-2xl border-2 border-dashed border-primary bg-background/80 text-sm font-medium text-primary">
          Drop files to attach
        </div>
      )}

      {attachments.length > 0 && (
        <div className="mb-1 flex flex-wrap gap-2 px-1 pt-1">
          {attachments.map((a) => (
            <div key={a.id} className="group relative flex items-center gap-2 rounded-xl border bg-background/60 p-1.5 pr-2">
              {a.previewUrl ? (
                <img src={a.previewUrl} alt={a.name} className="h-9 w-9 rounded-md object-cover" />
              ) : (
                <span className="flex h-9 w-9 items-center justify-center rounded-md bg-primary-soft text-primary">
                  <FileText className="h-4 w-4" />
                </span>
              )}
              <div className="min-w-0">
                <p className="max-w-[120px] truncate text-xs font-medium">{a.name}</p>
                <p className="text-[10px] text-muted-foreground">
                  {a.status === "uploading" && `${a.progress}%`}
                  {a.status === "done" && fmtSize(a.size)}
                  {a.status === "error" && <span className="text-destructive">Failed</span>}
                </p>
              </div>
              {a.status === "uploading" && <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />}
              {a.status === "done" && <Check className="h-3.5 w-3.5 text-success" />}
              {a.status === "error" && (
                <button onClick={() => void runUpload(a)} className="text-destructive" aria-label="Retry upload">
                  <RotateCw className="h-3.5 w-3.5" />
                </button>
              )}
              <button
                onClick={() => removeAttachment(a.id)}
                className="text-muted-foreground hover:text-foreground"
                aria-label="Remove attachment"
              >
                <X className="h-3.5 w-3.5" />
              </button>
              {a.status === "error" && a.error && (
                <span className="absolute -bottom-0.5 left-0 hidden max-w-[160px] truncate text-[9px] text-destructive group-hover:block" title={a.error}>
                  {a.error}
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      <textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submit();
          }
        }}
        rows={1}
        autoFocus={autoFocus}
        placeholder={placeholder}
        className="max-h-[200px] w-full resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-muted-foreground"
      />

      <div className="flex items-center justify-between px-1">
        <div className="relative flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setMenuOpen((o) => !o)}
            aria-label="Attach files"
            className="h-8 w-8"
          >
            <Paperclip className="h-4 w-4" />
          </Button>
          <span className="hidden text-[11px] text-muted-foreground sm:inline">Enter to send · Shift+Enter for newline</span>

          {menuOpen && (
            <>
              <div className="fixed inset-0 z-20" onClick={() => setMenuOpen(false)} />
              <div className="absolute bottom-10 left-0 z-30 w-56 rounded-xl border bg-popover p-1.5 shadow-card">
                <p className="px-2 py-1 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">Attach</p>
                {CATEGORIES.map((c) => (
                  <button
                    key={c.label}
                    onClick={() => openPicker(c.accept)}
                    className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-muted"
                  >
                    <span className="text-primary">{c.icon}</span>
                    {c.label}
                  </button>
                ))}
              </div>
            </>
          )}
        </div>

        {streaming ? (
          <Button size="icon" variant="destructive" onClick={onStop} aria-label="Stop generating">
            <Square className="h-4 w-4" />
          </Button>
        ) : (
          <Button
            size="icon"
            onClick={submit}
            disabled={(!value.trim() && attachments.length === 0) || attachments.some((a) => a.status !== "done")}
            aria-label="Send"
            className={cn((!value.trim() && attachments.length === 0) && "opacity-50")}
          >
            <ArrowUp className="h-4 w-4" />
          </Button>
        )}
      </div>

      <input
        ref={fileRef}
        type="file"
        multiple
        accept={acceptRef.current}
        className="hidden"
        onChange={(e) => e.target.files && addFiles(e.target.files)}
      />
    </div>
  );
}