import type { ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import DrillDownControls from "./DrillDownControls";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { DashboardChart } from "../types";
import { chartConfig, formatColumnLabel, formatDisplayText, formatTooltipValue, getChartKeys, rawChartData, withNumericValues } from "../utils/chartData";
import { pieColor, type Look } from "../utils/chartSettings";
import { aggregateDrillRows, canDrillDeeper, getDrillConfig, type DrillStep, type Row } from "../utils/drillDown";

interface ChartViewProps {
  chart: DashboardChart;
  look: Look;
  path: DrillStep[];
  onDrill: (column: string, value: unknown) => void;
  onDrillUp: () => void;
  onDrillReset: (depth?: number) => void;
}

const AXIS = { stroke: "#a5a3c7" };
interface TickProps {
  x: string | number;
  y: string | number;
  payload: { value: string | number };
}

const MARGIN = { top: 16, right: 24, left: 8, bottom: 56 };

const barRadius = (style: string): [number, number, number, number] => (style === "square" ? [0, 0, 0, 0] : style === "soft" ? [4, 4, 0, 0] : [10, 10, 0, 0]);
const barSize = (style: string) => (style === "thin" ? 42 : style === "thick" ? 100 : 76);

interface TooltipProps {
  active?: boolean;
  payload?: { name?: string; value?: unknown }[];
  label?: string | number;
}

function ChartTooltip({ active, payload, label }: TooltipProps) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="chart-tooltip">
      <strong>{label}</strong>
      {payload.map((item, index) => (
        <p key={`${item.name}-${index}`}>
          {formatColumnLabel(item.name)}: {formatTooltipValue(item.value)}
        </p>
      ))}
    </div>
  );
}

/** What a recharts click gives back: the row of the clicked mark. */
const clickedRow = (event: unknown): Row | undefined => {
  const e = event as { payload?: Row; activePayload?: { payload: Row }[] } | undefined;
  return e?.activePayload?.[0]?.payload ?? e?.payload ?? (e as Row | undefined);
};

export default function ChartView({ chart, look, path, onDrill, onDrillUp, onDrillReset }: ChartViewProps) {
  const type = chart.chart_type;
  const config = chartConfig(chart);
  const operation = config.operation;
  const raw = rawChartData(chart);
  const { xKey, yKey } = getChartKeys(raw, chart);

  const drill = getDrillConfig(type, config, raw, xKey);
  const drilling = drill.enabled && drill.hierarchy.length > 1;
  const level = Math.min(path.length, Math.max(drill.hierarchy.length - 1, 0));
  const counting = operation === "count" || config.aggregation === "count";
  const drillY = drilling && counting ? "Quantidade" : yKey;

  const data = withNumericValues(
    drilling
      ? aggregateDrillRows({
          rows: drill.rows,
          hierarchy: drill.hierarchy,
          path,
          yKey: drillY,
          sourceYKey: counting ? null : (config.drill_down?.metric_column ?? yKey),
          aggregation: config.aggregation ?? "sum",
          operation,
          limit: config.limit,
          sort: config.sort,
        })
      : raw,
    drillY,
  );

  const x = drilling ? (drill.hierarchy[level]?.column ?? null) : xKey;
  const y = drillY;
  const deeper = drilling && canDrillDeeper(drill.hierarchy, path);
  const cursor = deeper ? "pointer" : "default";

  const drillClick = (event: unknown) => {
    const row = clickedRow(event);
    if (deeper && row && x) onDrill(x, row[x]);
  };

  if (data.length === 0) return <p>Sem dados para exibir.{config.reason ? ` ${config.reason}` : ""}</p>;
  if (type !== "table" && (!x || !y)) return <p>Configuração do gráfico incompleta.</p>;

  const horizontal = type === "horizontal_bar";
  const round = type === "pie" || type === "donut";
  const wrapperStyle = {
    width: "100%",
    minWidth: round || horizontal ? 300 : Math.min(Math.max(data.length * 56, 320), 1600),
    height: horizontal ? Math.max(data.length * 46, 340) : round ? 440 : 420,
    backgroundColor: look.chartBackground,
    borderRadius: 16,
    padding: 12,
  };

  const frame = (chartElement: ReactNode) => (
    <>
      <DrillDownControls hierarchy={drill.hierarchy} path={path} canGoBack={path.length > 0} onBack={onDrillUp} onReset={onDrillReset} />
      <div className="overflow-x-auto rounded-2xl">
        <div style={wrapperStyle}>
          <ResponsiveContainer width="100%" height="100%">
            {chartElement as React.ReactElement}
          </ResponsiveContainer>
        </div>
      </div>
    </>
  );

  const grid = <CartesianGrid strokeDasharray={look.gridStyle} stroke={look.gridColor} />;
  const tooltip = <Tooltip content={<ChartTooltip />} />;
  const name = formatColumnLabel(y);

  const edges = type === "line" || type === "area";
  const xAxis = (
    <XAxis
      dataKey={x ?? undefined}
      padding={edges ? { left: 12, right: 12 } : undefined}
      interval={0}
      height={90}
      axisLine={AXIS}
      tickLine={AXIS}
      tick={({ x: tx, y: ty, payload }: TickProps) => (
        <text x={tx} y={Number(ty) + 12} fill={look.xAxisTextColor} fontSize={12} fontWeight={700} textAnchor="end" transform={`rotate(-30, ${tx}, ${ty})`}>
          {payload.value}
        </text>
      )}
    />
  );

  const yAxis = (withDataKey = false) => (
    <YAxis
      dataKey={withDataKey ? (y ?? undefined) : undefined}
      axisLine={AXIS}
      tickLine={AXIS}
      tick={({ x: tx, y: ty, payload }: TickProps) => (
        <text x={Number(tx) - 8} y={Number(ty) + 4} fill={look.yAxisTextColor} fontSize={12} fontWeight={700} textAnchor="end">
          {payload.value}
        </text>
      )}
    />
  );

  if (type === "kpi" || operation === "kpi") {
    return (
      <div className="overflow-x-auto rounded-2xl">
        <div style={wrapperStyle} className="flex flex-col items-center justify-center gap-2 text-center">
          <span className="text-sm opacity-70">{formatDisplayText(chart.title || formatColumnLabel(y))}</span>
          <strong className="text-5xl font-bold" style={{ color: look.chartColor }}>{formatTooltipValue(data[0]?.[y as string])}</strong>
        </div>
      </div>
    );
  }

  if (type === "table") {
    const columns = Object.keys(data[0]);
    return (
      <div className="overflow-x-auto rounded-2xl">
        <div className="rounded-xl border">
          <Table>
            <TableHeader>
              <TableRow>
                {columns.map((key) => (
                  <TableHead key={key}>{formatColumnLabel(key)}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((row, index) => (
                <TableRow key={index}>
                  {columns.map((key) => (
                    <TableCell key={key}>{String(row[key])}</TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </div>
    );
  }

  if (type === "line") {
    return frame(
      <LineChart data={data} margin={MARGIN} onClick={drillClick}>
        {grid}
        {xAxis}
        {yAxis()}
        {tooltip}
        <Line animationDuration={900} animationEasing="ease-out" type="monotone" dataKey={y as string} name={name} stroke={look.chartColor} strokeWidth={4} dot={{ r: 5, fill: look.chartColor, cursor }} />
      </LineChart>,
    );
  }

  if (type === "area") {
    return frame(
      <AreaChart data={data} margin={MARGIN} onClick={drillClick}>
        {grid}
        {xAxis}
        {yAxis()}
        {tooltip}
        <Area animationDuration={900} animationEasing="ease-out" type="monotone" dataKey={y as string} name={name} stroke={look.chartColor} fill={look.chartColor} fillOpacity={0.24} strokeWidth={4} />
      </AreaChart>,
    );
  }

  if (round) {
    return frame(
      <PieChart>
        {tooltip}
        {look.showLegend && <Legend verticalAlign="bottom" height={70} wrapperStyle={{ color: look.xAxisTextColor, fontWeight: 700, fontSize: 13 }} />}
        <Pie animationDuration={900} animationEasing="ease-out" data={data} dataKey={y as string} nameKey={x as string} innerRadius={type === "donut" ? "40%" : 0} outerRadius="80%" cy="45%" label onClick={drillClick} cursor={cursor}>
          {data.map((_, index) => (
            <Cell key={`slice-${index}`} fill={pieColor(look, index)} />
          ))}
        </Pie>
      </PieChart>,
    );
  }

  if (type === "scatter") {
    return frame(
      <ScatterChart margin={MARGIN} onClick={drillClick}>
        {grid}
        {xAxis}
        {yAxis(true)}
        {tooltip}
        <Scatter data={data} fill={look.chartColor} name={name} onClick={drillClick} cursor={cursor} />
      </ScatterChart>,
    );
  }

  if (horizontal) {
    return frame(
      <BarChart data={data} layout="vertical" margin={{ top: 16, right: 24, left: 8, bottom: 24 }}>
        {grid}
        <XAxis type="number" tick={{ fill: look.xAxisTextColor, fontSize: 12, fontWeight: 700 }} axisLine={AXIS} tickLine={AXIS} />
        <YAxis dataKey={x as string} type="category" width={120} tick={{ fill: look.yAxisTextColor, fontSize: 12, fontWeight: 700 }} axisLine={AXIS} tickLine={AXIS} />
        {tooltip}
        <Bar animationDuration={900} animationEasing="ease-out" dataKey={y as string} name={name} fill={look.chartColor} radius={[0, 10, 10, 0]} maxBarSize={Math.min(barSize(look.barStyle), 46)} minPointSize={4} onClick={drillClick} cursor={cursor} />
      </BarChart>,
    );
  }

  return frame(
    <BarChart data={data} margin={MARGIN} barCategoryGap="12%">
      {grid}
      {xAxis}
      {yAxis()}
      {tooltip}
      <Bar animationDuration={900} animationEasing="ease-out" dataKey={y as string} name={name} fill={look.chartColor} radius={barRadius(look.barStyle)} maxBarSize={barSize(look.barStyle)} minPointSize={4} onClick={drillClick} cursor={cursor} />
    </BarChart>,
  );
}
