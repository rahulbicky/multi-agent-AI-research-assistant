import { create } from "zustand";
import { uid } from "@/lib/utils";

export type Theme = "light" | "dark";

export interface Toast {
  id: string;
  title: string;
  description?: string;
  variant: "default" | "success" | "error";
}

interface UIState {
  theme: Theme;
  sidebarCollapsed: boolean;
  mobileNavOpen: boolean;
  pinnedThreads: string[];
  toasts: Toast[];
  toggleTheme: () => void;
  setTheme: (t: Theme) => void;
  toggleSidebar: () => void;
  setSidebarCollapsed: (v: boolean) => void;
  setMobileNav: (v: boolean) => void;
  togglePinThread: (tid: string) => void;
  toast: (t: Omit<Toast, "id">) => void;
  dismissToast: (id: string) => void;
}

const storedTheme = (localStorage.getItem("theme") as Theme) || "dark";
const storedPins: string[] = (() => {
  try {
    return JSON.parse(localStorage.getItem("pinnedThreads") || "[]");
  } catch {
    return [];
  }
})();

export const useUI = create<UIState>((set, get) => ({
  theme: storedTheme,
  sidebarCollapsed: localStorage.getItem("sidebarCollapsed") === "1",
  mobileNavOpen: false,
  pinnedThreads: storedPins,
  toasts: [],
  toggleTheme: () => {
    const next = get().theme === "dark" ? "light" : "dark";
    localStorage.setItem("theme", next);
    set({ theme: next });
  },
  setTheme: (t) => {
    localStorage.setItem("theme", t);
    set({ theme: t });
  },
  toggleSidebar: () => {
    const v = !get().sidebarCollapsed;
    localStorage.setItem("sidebarCollapsed", v ? "1" : "0");
    set({ sidebarCollapsed: v });
  },
  setSidebarCollapsed: (v) => {
    localStorage.setItem("sidebarCollapsed", v ? "1" : "0");
    set({ sidebarCollapsed: v });
  },
  setMobileNav: (v) => set({ mobileNavOpen: v }),
  togglePinThread: (tid) => {
    const cur = get().pinnedThreads;
    const next = cur.includes(tid) ? cur.filter((id) => id !== tid) : [tid, ...cur];
    localStorage.setItem("pinnedThreads", JSON.stringify(next));
    set({ pinnedThreads: next });
  },
  toast: (t) => {
    const id = uid("toast");
    set((s) => ({ toasts: [...s.toasts, { ...t, id }] }));
    setTimeout(() => get().dismissToast(id), 3800);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));