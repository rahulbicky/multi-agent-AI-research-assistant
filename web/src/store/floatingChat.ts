import { create } from "zustand";

export interface PageContextInfo {
  pageId: string;
  pageTitle: string;
  itemTitle?: string;
  itemType?: string;
  itemContent?: string;
  itemUrl?: string;
}

export interface DoubtTarget {
  threadId: string;
  messageIndex: number;
  originalPrompt: string;
  originalResponse: string;
  title?: string;
}

interface FloatingChatState {
  open: boolean;
  minimized: boolean;
  mode: "contextual" | "doubt";
  pageContext: PageContextInfo | null;
  doubtTarget: DoubtTarget | null;
  setPageContext: (ctx: PageContextInfo | null) => void;
  openContextual: () => void;
  openDoubt: (target: DoubtTarget) => void;
  toggleOpen: () => void;
  setMinimized: (v: boolean) => void;
  close: () => void;
}

export const useFloatingChat = create<FloatingChatState>((set, get) => ({
  open: false,
  minimized: false,
  mode: "contextual",
  pageContext: null,
  doubtTarget: null,
  setPageContext: (ctx) => set({ pageContext: ctx }),
  openContextual: () => set({ open: true, minimized: false, mode: "contextual" }),
  openDoubt: (target) => set({ open: true, minimized: false, mode: "doubt", doubtTarget: target }),
  toggleOpen: () => {
    const cur = get().open;
    set({ open: !cur, minimized: false });
  },
  setMinimized: (v) => set({ minimized: v }),
  close: () => set({ open: false, minimized: false }),
}));
