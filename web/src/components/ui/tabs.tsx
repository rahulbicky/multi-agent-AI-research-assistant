import { cn } from "@/lib/utils";

export interface TabItem {
  id: string;
  label: string;
  icon?: React.ReactNode;
  count?: number;
}

export function Tabs({
  items,
  active,
  onChange,
  className,
}: {
  items: TabItem[];
  active: string;
  onChange: (id: string) => void;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap gap-1 rounded-xl border bg-muted/40 p-1", className)}>
      {items.map((it) => (
        <button
          key={it.id}
          onClick={() => onChange(it.id)}
          className={cn(
            "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
            active === it.id
              ? "bg-card text-foreground shadow-sm"
              : "text-muted-foreground hover:text-foreground",
          )}
        >
          {it.icon}
          {it.label}
          {typeof it.count === "number" && (
            <span className="rounded-full bg-primary-soft px-1.5 text-xs text-primary">{it.count}</span>
          )}
        </button>
      ))}
    </div>
  );
}

export function FilterPills({
  items,
  active,
  onChange,
  className,
}: {
  items: string[];
  active: string;
  onChange: (v: string) => void;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap gap-2", className)}>
      {items.map((it) => (
        <button
          key={it}
          onClick={() => onChange(it)}
          className={cn(
            "rounded-full border px-3 py-1 text-xs font-medium transition-all",
            active === it
              ? "border-transparent bg-brand-gradient text-primary-foreground shadow-accent"
              : "bg-card text-muted-foreground hover:text-foreground",
          )}
        >
          {it}
        </button>
      ))}
    </div>
  );
}