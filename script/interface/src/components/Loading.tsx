import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

interface LoadingProps {
  label?: string;
  description?: string;
  compact?: boolean;
  overlay?: boolean;
  className?: string;
}

export default function Loading({ label = "Carregando...", description = "", compact = false, overlay = false, className }: LoadingProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex items-center gap-3 text-sm",
        compact ? "py-2" : "flex-col justify-center py-10 text-center",
        overlay && "bg-background/70 fixed inset-0 z-50 flex-col justify-center backdrop-blur-sm",
        className,
      )}
    >
      <Spinner className={compact ? "size-4" : "size-8"} />
      <span className="flex flex-col">
        <strong className="font-medium">{label}</strong>
        {description && <small className="text-muted-foreground">{description}</small>}
      </span>
    </div>
  );
}
