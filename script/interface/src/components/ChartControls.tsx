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
    <label className="chart-color-button">
      <span>{label}</span>
      <span className="chart-color-preview" style={{ backgroundColor: value }} />
      <input type="color" defaultValue={value} onBlur={(event) => onPick(event.target.value)} />
    </label>
  );
}

export default function ChartControls({ chart, index, look, editable, onChange, onPieColor }: ChartControlsProps) {
  const type = chart.chart_type;
  const title = <h3>{formatDisplayText(chart.title || `Gráfico ${index + 1}`)}</h3>;

  if (!editable) return <div className="dashboard-chart-top">{title}</div>;

  const pie = type === "pie" || type === "donut";
  const bars = type === "bar" || type === "horizontal_bar";
  const cartesian = ["bar", "horizontal_bar", "line", "area", "scatter"].includes(type);
  const rows = rawChartData(chart);
  const { xKey } = getChartKeys(rows, chart);

  return (
    <>
      <div className="dashboard-chart-top">
        {title}

        <div className="chart-custom-actions">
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

      {cartesian && (
        <div className="chart-style-panel">
          <label>
            Tipo dos traços
            <select value={look.gridStyle} onChange={(event) => onChange("gridStyle", event.target.value)}>
              <option value="3 3">Pontilhado</option>
              <option value="8 4">Tracejado</option>
              <option value="1 0">Linha sólida</option>
              <option value="1 8">Espaçado</option>
            </select>
          </label>

          {bars && (
            <label>
              Estilo das barras
              <select value={look.barStyle} onChange={(event) => onChange("barStyle", event.target.value)}>
                <option value="rounded">Arredondada</option>
                <option value="soft">Levemente arredondada</option>
                <option value="square">Quadrada</option>
                <option value="thin">Fina</option>
                <option value="thick">Grossa</option>
              </select>
            </label>
          )}
        </div>
      )}

      {pie && (
        <div className="chart-style-panel chart-pie-settings-panel">
          <label className="chart-toggle-label">
            Legenda
            <select value={look.showLegend ? "true" : "false"} onChange={(event) => onChange("showLegend", event.target.value === "true")}>
              <option value="true">Mostrar</option>
              <option value="false">Ocultar</option>
            </select>
          </label>

          <div className="chart-slice-colors">
            <span>Cores das partes</span>

            <div className="chart-slice-color-grid">
              {rows.map((row, slice) => {
                const label = xKey ? String(row[xKey] ?? `Parte ${slice + 1}`) : `Parte ${slice + 1}`;

                return (
                  <label className="chart-slice-color-item" key={`${chart.id}-slice-${slice}`} title={label}>
                    <span>{label}</span>
                    <input type="color" value={pieColor(look, slice)} onChange={(event) => onPieColor(slice, event.target.value)} />
                  </label>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
