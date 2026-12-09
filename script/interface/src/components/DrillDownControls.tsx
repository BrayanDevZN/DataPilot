import { ChevronLeft, Home } from "lucide-react";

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
    <div className="drilldown-controls">
      <button type="button" className="drilldown-back-button" onClick={onBack} disabled={!canGoBack} title="Voltar um nível">
        <ChevronLeft size={16} />
        <span>Voltar</span>
      </button>

      <div className="drilldown-breadcrumb" aria-label="Caminho do drill-down">
        <button type="button" onClick={() => onReset()} disabled={!canGoBack}>
          <Home size={14} />
          <span>{hierarchy[0].label || hierarchy[0].column}</span>
        </button>

        {path.map((step, index) => (
          <span className="drilldown-crumb" key={`${step.column}-${step.value}-${index}`}>
            <span>/</span>
            <button type="button" onClick={() => onReset(index + 1)}>
              {step.value}
            </button>
          </span>
        ))}

        <span className="drilldown-current">
          <span>/</span>
          <strong>{currentLevel.label || currentLevel.column}</strong>
        </span>
      </div>
    </div>
  );
}
