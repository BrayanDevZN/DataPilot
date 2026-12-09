import { cn } from "@/lib/utils";

/** Three bouncing dots: "the AI is writing". */
export default function TypingDots({ className, label = "A IA está escrevendo" }: { className?: string; label?: string }) {
  return (
    <span role="status" aria-label={label} className={cn("inline-flex items-center gap-1.5 py-1", className)}>
      <span className="typing-dot" />
      <span className="typing-dot" />
      <span className="typing-dot" />
    </span>
  );
}
