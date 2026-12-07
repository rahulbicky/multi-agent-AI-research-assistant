import * as React from "react";
import { Copy, HelpCircle, NotebookPen, Sparkles } from "lucide-react";
import { useFloatingChat } from "@/store/floatingChat";
import { useUI } from "@/store/ui";
import { SaveToNoteDialog } from "./SaveToNoteDialog";

interface Props {
  containerRef: React.RefObject<HTMLElement>;
  sourceTitle?: string;
  sourceUrl?: string;
}

export function SelectionToolbar({ containerRef, sourceTitle = "", sourceUrl = "" }: Props) {
  const { openDoubt } = useFloatingChat();
  const { toast } = useUI();
  const [selected, setSelected] = React.useState("");
  const [pos, setPos] = React.useState<{ top: number; left: number } | null>(null);
  const [saveOpen, setSaveOpen] = React.useState(false);

  React.useEffect(() => {
    const handleSelection = () => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed || !sel.rangeCount) {
        setPos(null);
        return;
      }
      const text = sel.toString().trim();
      if (text.length < 4) {
        setPos(null);
        return;
      }
      const container = containerRef.current;
      const anchor = sel.anchorNode;
      if (!container || !anchor || !container.contains(anchor)) {
        setPos(null);
        return;
      }
      const rect = sel.getRangeAt(0).getBoundingClientRect();
      if (!rect || (rect.width === 0 && rect.height === 0)) {
        setPos(null);
        return;
      }
      setSelected(text);
      setPos({
        top: Math.max(12, rect.top - 46),
        left: Math.min(window.innerWidth - 360, Math.max(12, rect.left + rect.width / 2 - 170)),
      });
    };

    document.addEventListener("mouseup", handleSelection);
    document.addEventListener("keyup", handleSelection);
    return () => {
      document.removeEventListener("mouseup", handleSelection);
      document.removeEventListener("keyup", handleSelection);
    };
  }, [containerRef]);

  const clearSelection = () => {
    setPos(null);
    window.getSelection()?.removeAllRanges();
  };

  return (
    <>
      {pos && selected && (
        <div
          style={{ top: pos.top, left: pos.left }}
          className="fixed z-[80] flex items-center gap-1 rounded-full border bg-popover/95 px-2 py-1 text-xs shadow-xl backdrop-blur-md"
          onMouseDown={(e) => e.preventDefault()}
        >
          <button
            type="button"
            onClick={() => {
              openDoubt({
                threadId: `sel_${Date.now()}`,
                messageIndex: 0,
                originalPrompt: sourceTitle || "Selected Research Excerpt",
                originalResponse: selected,
                title: "Ask Doubt on Selection",
              });
              clearSelection();
            }}
            className="flex items-center gap-1 rounded-full px-2.5 py-1 font-medium text-foreground hover:bg-primary/10 hover:text-primary"
          >
            <HelpCircle className="h-3.5 w-3.5" /> Ask Doubt
          </button>
          <button
            type="button"
            onClick={() => {
              openDoubt({
                threadId: `exp_${Date.now()}`,
                messageIndex: 0,
                originalPrompt: "Explain the following excerpt simply in plain English with key takeaways:",
                originalResponse: selected,
                title: "Explain Simply",
              });
              clearSelection();
            }}
            className="flex items-center gap-1 rounded-full px-2.5 py-1 font-medium text-foreground hover:bg-primary/10 hover:text-primary"
          >
            <Sparkles className="h-3.5 w-3.5" /> Explain Simply
          </button>
          <button
            type="button"
            onClick={() => {
              setSaveOpen(true);
              setPos(null);
            }}
            className="flex items-center gap-1 rounded-full px-2.5 py-1 font-medium text-foreground hover:bg-primary/10 hover:text-primary"
          >
            <NotebookPen className="h-3.5 w-3.5" /> Save to Notebook
          </button>
          <button
            type="button"
            onClick={() => {
              void navigator.clipboard.writeText(selected);
              toast({ title: "Copied selection", variant: "success" });
              clearSelection();
            }}
            className="flex items-center gap-1 rounded-full px-2 py-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            aria-label="Copy selection"
          >
            <Copy className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      <SaveToNoteDialog
        open={saveOpen}
        onClose={() => {
          setSaveOpen(false);
          clearSelection();
        }}
        selectedText={selected}
        sourceTitle={sourceTitle}
        sourceUrl={sourceUrl}
      />
    </>
  );
}
