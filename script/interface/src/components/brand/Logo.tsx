import { useId } from "react";

import { cn } from "@/lib/utils";

interface LogoProps {
  className?: string;
  /** Only the mark, no wordmark. */
  markOnly?: boolean;
}

/** The DataPilot mark: a faceted gem with rising bars. */
export function LogoMark({ className }: { className?: string }) {
  const id = useId();

  return (
    <svg viewBox="0 0 64 64" className={cn("size-9 drop-shadow-[0_6px_14px_var(--glow)]", className)} aria-hidden>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" style={{ stopColor: "var(--brand-from)" }} />
          <stop offset="1" style={{ stopColor: "var(--brand-to)" }} />
        </linearGradient>
      </defs>
      <path d="M32 3 56 17v30L32 61 8 47V17z" fill={`url(#${id})`} />
      <path d="M32 3 56 17 32 31 8 17z" fill="#fff" opacity=".22" />
      <path d="M32 31 56 17v30L32 61z" fill="#000" opacity=".12" />
      <path d="M19 43V33h6v10zm10 0V26h6v17zm10 0V19h6v24z" fill="#fff" />
    </svg>
  );
}

export default function Logo({ className, markOnly = false }: LogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      {!markOnly && (
        <span className="text-lg font-bold tracking-tight">
          Data<span className="text-gradient">Pilot</span>
        </span>
      )}
    </span>
  );
}
