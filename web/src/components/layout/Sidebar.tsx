import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  BookMarked,
  Building2,
  ChevronLeft,
  ChevronRight,
  Compass,
  FileText,
  Globe2,
  History,
  Home,
  Menu,
  MessageSquarePlus,
  MoreHorizontal,
  Moon,
  NotebookPen,
  Pencil,
  Pin,
  Search,
  Settings,
  Sun,
  Trash2,
  Upload,
  User,
  X,
} from "lucide-react";
import * as React from "react";
import { conversationsApi, libraryApi } from "@/lib/api";
import type { Thread } from "@/lib/types";
import { cn, groupThreadsByDate } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Dialog } from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/spinner";

const NAV = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/chat", label: "AI Chat", icon: MessageSquarePlus },
  { to: "/workspace", label: "Research Workspace", icon: Compass },
  { to: "/intelligence", label: "AI Intelligence Hub", icon: Globe2 },
  { to: "/india", label: "India AI Discovery", icon: Globe2 },
  { to: "/organizations", label: "Organizations", icon: Building2 },
  { to: "/library", label: "Research Library", icon: BookMarked },
  { to: "/notebook", label: "Research Notebook", icon: NotebookPen },
  { to: "/history", label: "History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { theme, toggleTheme, sidebarCollapsed, toggleSidebar, mobileNavOpen, setMobileNav, pinnedThreads, togglePinThread, toast } = useUI();
  const [threads, setThreads] = React.useState<Thread[]>([]);
  const [query, setQuery] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [menuFor, setMenuFor] = React.useState<string | null>(null);
  const [renameFor, setRenameFor] = React.useState<Thread | null>(null);
  const [renameValue, setRenameValue] = React.useState("");
  const fileRef = React.useRef<HTMLInputElement>(null);

  const activeThread = location.pathname.startsWith("/chat/") ? location.pathname.split("/")[2] : null;

  const refresh = React.useCallback(async () => {
    try {
      const res = await conversationsApi.list();
      setThreads(res.threads);
    } catch {
      /* ignore */
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void refresh();
  }, [refresh, location.pathname]);

  const filtered = React.useMemo(() => {
    if (!query.trim()) return threads;
    const q = query.toLowerCase();
    return threads.filter((t) => t.title.toLowerCase().includes(q));
  }, [threads, query]);

  const pinnedList = React.useMemo(
    () => filtered.filter((t) => pinnedThreads.includes(t.thread_id)),
    [filtered, pinnedThreads],
  );
  const unpinnedList = React.useMemo(
    () => filtered.filter((t) => !pinnedThreads.includes(t.thread_id)),
    [filtered, pinnedThreads],
  );
  const groups = React.useMemo(() => groupThreadsByDate(unpinnedList), [unpinnedList]);

  const newChat = () => {
    navigate("/chat");
    setMobileNav(false);
  };

  const onUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const tid = activeThread || "uploads";
    toast({ title: "Uploading document…", variant: "default" });
    try {
      const res = await libraryApi.upload(file, tid);
      if (res.ok) toast({ title: "Document indexed", description: file.name, variant: "success" });
      else toast({ title: "Upload failed", description: res.error, variant: "error" });
    } catch (err) {
      toast({ title: "Upload failed", description: String(err), variant: "error" });
    } finally {
      e.target.value = "";
    }
  };

  const removeThread = async (e: React.MouseEvent, tid: string) => {
    e.stopPropagation();
    setMenuFor(null);
    try {
      await conversationsApi.remove(tid);
      setThreads((prev) => prev.filter((t) => t.thread_id !== tid));
      if (activeThread === tid) navigate("/chat");
      toast({ title: "Conversation deleted", variant: "success" });
    } catch {
      toast({ title: "Could not delete conversation", variant: "error" });
    }
  };

  const openRename = (t: Thread) => {
    setMenuFor(null);
    setRenameFor(t);
    setRenameValue(t.title || "");
  };

  const submitRename = async () => {
    if (!renameFor || !renameValue.trim()) return;
    try {
      await conversationsApi.rename(renameFor.thread_id, renameValue.trim());
      setThreads((prev) => prev.map((t) => (t.thread_id === renameFor.thread_id ? { ...t, title: renameValue.trim() } : t)));
      toast({ title: "Conversation renamed", variant: "success" });
      setRenameFor(null);
    } catch {
      toast({ title: "Rename failed", variant: "error" });
    }
  };

  return (
    <>
      {/* Mobile backdrop */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm md:hidden" onClick={() => setMobileNav(false)} />
      )}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex flex-col border-r bg-card/70 backdrop-blur-xl transition-all duration-300",
          sidebarCollapsed ? "md:w-[76px]" : "md:w-[280px]",
          "w-[280px]",
          mobileNavOpen ? "translate-x-0" : "-translate-x-full md:translate-x-0",
        )}
      >
        {/* Brand */}
        <div className="flex h-16 items-center gap-2 px-4">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-gradient text-lg shadow-accent">
            ✦
          </div>
          {!sidebarCollapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-bold leading-tight">AI Research Platform</p>
              <p className="truncate text-[11px] text-muted-foreground">Multi-agent intelligence</p>
            </div>
          )}
          <button className="ml-auto rounded-md p-1 text-muted-foreground hover:text-foreground md:hidden" onClick={() => setMobileNav(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* New chat + collapse */}
        <div className="flex items-center gap-2 px-3">
          <Button onClick={newChat} className="flex-1" size="sm">
            <MessageSquarePlus className="h-4 w-4" />
            {!sidebarCollapsed && "New Research"}
          </Button>
          <button
            onClick={toggleSidebar}
            className="hidden rounded-md p-2 text-muted-foreground hover:bg-muted hover:text-foreground md:inline-flex"
            aria-label="Toggle sidebar"
          >
            {sidebarCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        {/* Nav */}
        <nav className="mt-3 space-y-1 px-3">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileNav(false)}
              title={sidebarCollapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                  isActive ? "bg-primary-soft text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )
              }
            >
              <item.icon className="h-4 w-4 shrink-0" />
              {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
            </NavLink>
          ))}
        </nav>

        {/* History */}
        {!sidebarCollapsed && (
          <div className="mt-4 flex min-h-0 flex-1 flex-col px-3">
            <div className="relative mb-2">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search conversations…"
                className="h-9 pl-8 text-xs"
              />
            </div>
            <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pb-3 pr-1">
              {loading ? (
                <div className="flex justify-center py-6 text-muted-foreground">
                  <Spinner />
                </div>
              ) : filtered.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-muted-foreground">No conversations yet</p>
              ) : (
                <>
                  {pinnedList.length > 0 && (
                    <div>
                      <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wide text-primary">📌 Pinned</p>
                      {pinnedList.map((t) => (
                        <div
                          key={`pin-${t.thread_id}`}
                          className={cn(
                            "group relative flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm",
                            activeThread === t.thread_id ? "bg-primary-soft text-primary" : "hover:bg-muted",
                          )}
                        >
                          <button
                            onClick={() => navigate(`/chat/${t.thread_id}`)}
                            className="min-w-0 flex-1 truncate text-left font-medium"
                          >
                            {t.title || "Chat"}
                          </button>
                          <button
                            onClick={() => togglePinThread(t.thread_id)}
                            className="rounded p-1 text-primary opacity-70 hover:opacity-100"
                            title="Unpin conversation"
                            aria-label="Unpin conversation"
                          >
                            <Pin className="h-3 w-3" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  {Object.entries(groups).map(([label, items]) =>
                    items.length ? (
                      <div key={label}>
                        <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
                        {items.map((t) => (
                          <div
                            key={t.thread_id}
                            className={cn(
                              "group relative flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm",
                              activeThread === t.thread_id ? "bg-primary-soft text-primary" : "hover:bg-muted",
                            )}
                          >
                            <button
                              onClick={() => navigate(`/chat/${t.thread_id}`)}
                              className="min-w-0 flex-1 truncate text-left"
                            >
                              {t.title || "Chat"}
                            </button>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                setMenuFor((cur) => (cur === t.thread_id ? null : t.thread_id));
                              }}
                              className={cn(
                                "rounded p-1 text-muted-foreground hover:text-foreground",
                                menuFor === t.thread_id ? "block" : "hidden group-hover:block",
                              )}
                              aria-label="Conversation actions"
                            >
                              <MoreHorizontal className="h-3.5 w-3.5" />
                            </button>
                            {menuFor === t.thread_id && (
                              <>
                                <div className="fixed inset-0 z-30" onClick={() => setMenuFor(null)} />
                                <div className="absolute right-1 top-8 z-40 w-40 rounded-lg border bg-popover p-1 shadow-card">
                                  <button
                                    onClick={() => {
                                      togglePinThread(t.thread_id);
                                      setMenuFor(null);
                                    }}
                                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs hover:bg-muted"
                                  >
                                    <Pin className="h-3.5 w-3.5" /> Pin
                                  </button>
                                  <button
                                    onClick={() => openRename(t)}
                                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs hover:bg-muted"
                                  >
                                    <Pencil className="h-3.5 w-3.5" /> Rename
                                  </button>
                                  <button
                                    onClick={(e) => removeThread(e, t.thread_id)}
                                    className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs text-destructive hover:bg-destructive/10"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" /> Delete
                                  </button>
                                </div>
                              </>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : null,
                  )}
                </>
              )}
            </div>
          </div>
        )}

        {/* User profile */}
        <div className="border-t p-3">
          <NavLink
            to="/settings"
            onClick={() => setMobileNav(false)}
            title={sidebarCollapsed ? "Profile & settings" : undefined}
            className="flex items-center gap-2 rounded-lg px-1 py-1 hover:bg-muted"
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-gradient text-white shadow-accent">
              <User className="h-4 w-4" />
            </span>
            {!sidebarCollapsed && (
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium leading-tight">Local Researcher</span>
                <span className="block truncate text-[11px] text-muted-foreground">Personal workspace</span>
              </span>
            )}
          </NavLink>
        </div>

        {/* Footer actions */}
        <div className="border-t p-3">
          <div className="flex items-center gap-1">
            <input ref={fileRef} type="file" className="hidden" accept=".pdf,.docx,.txt,.md,.markdown,.csv,.xlsx,.pptx,.png,.jpg,.jpeg,.webp,.zip,.json,.py,.ipynb" onChange={onUpload} />
            <Button variant="ghost" size="sm" className="flex-1 justify-start" onClick={() => fileRef.current?.click()}>
              <Upload className="h-4 w-4" />
              {!sidebarCollapsed && "Upload"}
            </Button>
            <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label="Toggle theme">
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>
          </div>
        </div>

        <Dialog open={!!renameFor} onClose={() => setRenameFor(null)} title="Rename conversation">
          <div className="space-y-3 py-2">
            <Input value={renameValue} onChange={(e) => setRenameValue(e.target.value)} autoFocus placeholder="Conversation title" />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" size="sm" onClick={() => setRenameFor(null)}>Cancel</Button>
              <Button size="sm" onClick={submitRename} disabled={!renameValue.trim()}>Save</Button>
            </div>
          </div>
        </Dialog>
      </aside>
    </>
  );
}