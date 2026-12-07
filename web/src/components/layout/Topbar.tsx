import { useLocation, useNavigate } from "react-router-dom";
import { ArrowLeft, Bell, Menu, Moon, Plus, Sun } from "lucide-react";
import * as React from "react";
import { systemApi } from "@/lib/api";
import type { Notification } from "@/lib/types";
import { formatRelative } from "@/lib/utils";
import { useUI } from "@/store/ui";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const TITLES: Record<string, string> = {
  "/": "Home",
  "/chat": "AI Chat",
  "/workspace": "Research Workspace",
  "/intelligence": "AI Intelligence Hub",
  "/india": "India AI Discovery",
  "/organizations": "Organization Intelligence",
  "/library": "Research Library",
  "/notebook": "Research Notebook",
  "/history": "Research History",
  "/settings": "Settings",
};

function NotificationsBell() {
  const [open, setOpen] = React.useState(false);
  const [items, setItems] = React.useState<Notification[]>([]);
  const [unread, setUnread] = React.useState(0);
  const ref = React.useRef<HTMLDivElement>(null);

  const load = React.useCallback(async () => {
    try {
      const res = await systemApi.notifications();
      setItems(res.notifications);
      setUnread(res.unread);
    } catch {
      /* ignore */
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load]);

  React.useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <div className="relative" ref={ref}>
      <Button variant="ghost" size="icon" onClick={() => { setOpen((v) => !v); if (!open) void load(); }} aria-label="Notifications">
        <Bell className="h-5 w-5" />
        {unread > 0 && <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-destructive" />}
      </Button>
      {open && (
        <div className="absolute right-0 top-12 z-50 w-80 rounded-xl border bg-popover p-2 shadow-card">
          <div className="flex items-center justify-between px-2 py-1.5">
            <p className="text-sm font-semibold">Notifications</p>
            {unread > 0 && (
              <button
                className="text-xs text-primary hover:underline"
                onClick={async () => {
                  await systemApi.markRead();
                  setUnread(0);
                  setItems((prev) => prev.map((n) => ({ ...n, is_read: 1 })));
                }}
              >
                Mark all read
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto">
            {items.length === 0 ? (
              <p className="px-2 py-6 text-center text-xs text-muted-foreground">You're all caught up</p>
            ) : (
              items.map((n) => (
                <a
                  key={n.notif_id}
                  href={n.url || "#"}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex gap-2 rounded-lg px-2 py-2 hover:bg-muted"
                >
                  <span className={n.is_read ? "mt-1.5 h-1.5 w-1.5 rounded-full bg-transparent" : "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary"} />
                  <div className="min-w-0">
                    <p className="truncate text-sm">{n.title}</p>
                    <p className="text-[11px] text-muted-foreground">{formatRelative(n.created_at)}</p>
                  </div>
                </a>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export function Topbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { theme, toggleTheme, setMobileNav } = useUI();
  const title = TITLES[location.pathname] || (location.pathname.startsWith("/chat") ? "AI Chat" : "AI Research Platform");

  const isHome = location.pathname === "/";
  const goBack = () => {
    if (window.history.length > 1) navigate(-1);
    else navigate("/");
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-background/70 px-4 backdrop-blur-xl">
      <button className="rounded-md p-2 text-muted-foreground hover:bg-muted md:hidden" onClick={() => setMobileNav(true)} aria-label="Menu">
        <Menu className="h-5 w-5" />
      </button>
      {!isHome && (
        <Button
          variant="ghost"
          size="icon"
          onClick={goBack}
          aria-label="Back"
          title="Go back"
          className="h-8 w-8 shrink-0"
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
      )}
      <h1 className="flex-1 truncate text-base font-semibold sm:text-lg">{title}</h1>
      <div className="flex items-center gap-1">
        <NotificationsBell />
        <Button variant="ghost" size="icon" className="md:hidden" onClick={toggleTheme} aria-label="Theme">
          {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </Button>
        <Button size="sm" onClick={() => navigate("/chat")} className="hidden sm:inline-flex">
          <Plus className="h-4 w-4" /> New Research
        </Button>
      </div>
    </header>
  );
}