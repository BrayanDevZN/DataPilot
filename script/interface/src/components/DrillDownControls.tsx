import { ChevronLeft, Home } from "lucide-react";

import { Button } from "@/components/ui/button";

import type { DrillStep, HierarchyLevel } from "../utils/drillDown";

interface DrillDownControlsProps {
  hierarchy: HierarchyLevel[];
  path: DrillStep[];
  canGoBack: boolean;
  onBack: () => void;
  /** Goes back to `depth` steps of the path (the start when omitted). */
  onReset: (depth?: number) => void;
}

export default function DrillDownControls({ hierarchy, path, canGoBack, onBack, onReset }: DrillDownControlsProps) {
  if (hierarchy.length < 2) return null;

  const currentLevel = hierarchy[Math.min(path.length, hierarchy.length - 1)];

  return (
    <div className="mb-2 flex flex-wrap items-center gap-2">
      <Button type="button" variant="outline" size="sm" onClick={onBack} disabled={!canGoBack}>
        <ChevronLeft data-icon="inline-start" /> Voltar
      </Button>

      <nav className="text-muted-foreground flex flex-wrap items-center gap-1 text-sm" aria-label="Caminho do drill-down">
        <Button type="button" variant="ghost" size="sm" onClick={() => onReset()} disabled={!canGoBack}>
          <Home data-icon="inline-start" /> {hierarchy[0].label || hierarchy[0].column}
        </Button>

        {path.map((step, index) => (
          <span className="flex items-center gap-1" key={`${step.column}-${step.value}-${index}`}>
            <span>/</span>
            <Button type="button" variant="ghost" size="sm" onClick={() => onReset(index + 1)}>
              {step.value}
            </Button>
          </span>
        ))}

        <span className="flex items-center gap-1">
          <span>/</span>
          <strong className="text-foreground">{currentLevel.label || currentLevel.column}</strong>
        </span>
      </nav>
    </div>
  );
}
