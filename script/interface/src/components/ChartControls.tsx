import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { DashboardChart } from "../types";
import { formatDisplayText, getChartKeys, rawChartData } from "../utils/chartData";
import { pieColor, type Look } from "../utils/chartSettings";

interface ChartControlsProps {
  chart: DashboardChart;
  index: number;
  look: Look;
  editable: boolean;
  onChange: <K extends keyof Look>(key: K, value: Look[K]) => void;
  onPieColor: (index: number, value: string) => void;
}

interface ColorFieldProps {
  label: string;
  value: string;
  onPick: (value: string) => void;
}

function ColorField({ label, value, onPick }: ColorFieldProps) {
  return (
    <label className="hover:bg-accent flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-colors">
      <span className="text-muted-foreground">{label}</span>
      <span className="size-5 rounded-md border" style={{ backgroundColor: value }} />
      <input type="color" defaultValue={value} onBlur={(event) => onPick(event.target.value)} className="sr-only" />
    </label>
  );
}

interface MiniSelectProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: [string, string][];
}

function MiniSelect({ label, value, onChange, options }: MiniSelectProps) {
  return (
    <label className="flex items-center gap-2 text-xs">
      <span className="text-muted-foreground">{label}</span>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger size="sm" className="w-44">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectGroup>
            {options.map(([optionValue, text]) => (
              <SelectItem key={optionValue} value={optionValue}>
                {text}
              </SelectItem>
            ))}
          </SelectGroup>
        </SelectContent>
      </Select>
    </label>
  );
}

export default function ChartControls({ chart, index, look, editable, onChange, onPieColor }: ChartControlsProps) {
  const type = chart.chart_type;
  const title = <h3 className="text-base font-semibold">{formatDisplayText(chart.title || `Gráfico ${index + 1}`)}</h3>;

  if (!editable) return <div className="mb-3">{title}</div>;

  const pie = type === "pie" || type === "donut";
  const bars = type === "bar" || type === "horizontal_bar";
  const cartesian = ["bar", "horizontal_bar", "line", "area", "scatter"].includes(type);
  const rows = rawChartData(chart);
  const { xKey } = getChartKeys(rows, chart);

  return (
    <div className="mb-3 flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {title}

        <div className="flex flex-wrap gap-1.5">
          {!pie && <ColorField label="Gráfico" value={look.chartColor} onPick={(value) => onChange("chartColor", value)} />}
          <ColorField label="Fundo" value={look.chartBackground} onPick={(value) => onChange("chartBackground", value)} />

          {cartesian && (
            <>
              <ColorField label="Texto X" value={look.xAxisTextColor} onPick={(value) => onChange("xAxisTextColor", value)} />
              <ColorField label="Texto Y" value={look.yAxisTextColor} onPick={(value) => onChange("yAxisTextColor", value)} />
              <ColorField label="Traços" value={look.gridColor} onPick={(value) => onChange("gridColor", value)} />
            </>
          )}
        </div>
      </div>

      {(cartesian || pie) && (
        <div className="flex flex-wrap gap-3">
          {cartesian && (
            <MiniSelect
              label="Traços"
              value={look.gridStyle}
              onChange={(value) => onChange("gridStyle", value)}
              options={[["3 3", "Pontilhado"], ["8 4", "Tracejado"], ["1 0", "Linha sólida"], ["1 8", "Espaçado"]]}
            />
          )}

          {bars && (
            <MiniSelect
              label="Barras"
              value={look.barStyle}
              onChange={(value) => onChange("barStyle", value)}
              options={[["rounded", "Arredondada"], ["soft", "Levemente arredondada"], ["square", "Quadrada"], ["thin", "Fina"], ["thick", "Grossa"]]}
            />
          )}

          {pie && <MiniSelect label="Legenda" value={look.showLegend ? "true" : "false"} onChange={(value) => onChange("showLegend", value === "true")} options={[["true", "Mostrar"], ["false", "Ocultar"]]} />}
        </div>
      )}

      {pie && (
        <div className="flex flex-col gap-2">
          <span className="text-muted-foreground text-xs">Cores das partes</span>
          <div className="flex flex-wrap gap-2">
            {rows.map((row, slice) => {
              const label = xKey ? String(row[xKey] ?? `Parte ${slice + 1}`) : `Parte ${slice + 1}`;

              return (
                <label className="flex items-center gap-2 rounded-lg border px-2 py-1 text-xs" key={`${chart.id}-slice-${slice}`} title={label}>
                  <input type="color" value={pieColor(look, slice)} onChange={(event) => onPieColor(slice, event.target.value)} className="size-5 cursor-pointer rounded border-0 bg-transparent p-0" />
                  <span className="max-w-28 truncate">{label}</span>
                </label>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
