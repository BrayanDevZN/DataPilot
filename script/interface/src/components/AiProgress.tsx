import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Check, Sparkles } from "lucide-react";

import { cn } from "@/lib/utils";

interface AiProgressProps {
  /** What the AI is doing right now; every new value becomes a new step of the list. */
  current: string;
  description?: string;
  className?: string;
}

/** The steps of a long AI task appear one by one as they start; the ones already done get a check. */
export default function AiProgress({ current, description, className }: AiProgressProps) {
  const [steps, setSteps] = useState<string[]>([]);

  useEffect(() => {
    setSteps((previous) => (current && previous[previous.length - 1] !== current ? [...previous, current] : previous));
  }, [current]);

  return (
    <div role="status" aria-live="polite" className={cn("glass gradient-border flex flex-col gap-4 rounded-2xl p-5", className)}>
      <div className="flex items-center gap-3">
        <span className="relative grid size-10 place-items-center">
          <span className="bg-primary/30 absolute inset-0 animate-ring rounded-full" />
          <span className="bg-brand text-primary-foreground relative grid size-10 place-items-center rounded-full">
            <Sparkles className="size-5" />
          </span>
        </span>
        <div className="flex flex-col">
          <strong className="text-sm font-semibold">A IA está trabalhando</strong>
          {description && <small className="text-muted-foreground">{description}</small>}
        </div>
      </div>

      <ul className="flex flex-col gap-2">
        <AnimatePresence initial={false}>
          {steps.map((step, index) => {
            const active = index === steps.length - 1;
            return (
              <motion.li key={step} initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }} className="flex items-center gap-2.5 text-sm">
                <span className={cn("grid size-5 shrink-0 place-items-center rounded-full", active ? "bg-primary/15" : "bg-primary text-primary-foreground")}>
                  {active ? <span className="typing-dot !size-1.5" /> : <Check className="size-3" />}
                </span>
                <span className={active ? "text-foreground" : "text-muted-foreground"}>{step}</span>
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>

      <div className="flex flex-col gap-2" aria-hidden>
        <div className="skeleton-stream h-2.5 w-full" />
        <div className="skeleton-stream h-2.5 w-4/5" />
        <div className="skeleton-stream h-2.5 w-3/5" />
      </div>
    </div>
  );
}
