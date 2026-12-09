import type { LucideIcon } from "lucide-react";
import { BarChart3, Bot, Database, LineChart, PieChart, Sparkles } from "lucide-react";
import type { CSSProperties } from "react";

import { cn } from "@/lib/utils";

const ICONS: LucideIcon[] = [BarChart3, Bot, Database, LineChart, PieChart, Sparkles];

interface Cube3DProps {
  size?: number;
  className?: string;
}

/** A cube that turns on its own; its faces carry the product's icons. */
export default function Cube3D({ size = 140, className }: Cube3DProps) {
  return (
    <div className={cn("scene", className)} aria-hidden>
      <div className="cube" style={{ "--s": `${size}px` } as CSSProperties}>
        {ICONS.map((Icon, index) => (
          <div className="cube-face" key={index}>
            <Icon style={{ width: size * 0.38, height: size * 0.38 }} strokeWidth={1.6} />
          </div>
        ))}
      </div>
    </div>
  );
}
