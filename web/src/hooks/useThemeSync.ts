import * as React from "react";
import { useUI } from "@/store/ui";

/** Keeps the <html> class in sync with the persisted theme. */
export function useThemeSync() {
  const theme = useUI((s) => s.theme);
  React.useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);
}