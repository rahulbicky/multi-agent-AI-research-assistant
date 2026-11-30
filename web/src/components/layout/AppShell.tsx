import { AnimatePresence, motion } from "framer-motion";
import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";
import { FloatingChatWidget } from "@/components/chat/FloatingChatWidget";
import { Toaster } from "@/components/ui/toaster";
import { useUI } from "@/store/ui";
import { cn } from "@/lib/utils";

export function AppShell() {
  const sidebarCollapsed = useUI((s) => s.sidebarCollapsed);
  const location = useLocation();
  return (
    <div className="min-h-screen">
      <Sidebar />
      <div className={cn("transition-all duration-300", sidebarCollapsed ? "md:pl-[76px]" : "md:pl-[280px]")}>
        <Topbar />
        {/* overflow-x-hidden prevents horizontal scroll from negative-margin composer trick;
            overflow-y stays auto (not hidden) so sticky/fixed children work correctly */}
        <main className="relative mx-auto w-full max-w-[1400px] overflow-x-hidden px-4 py-6 sm:px-6">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={location.pathname.split("/")[1] || "home"}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
      <FloatingChatWidget />
      <Toaster />
    </div>
  );
}