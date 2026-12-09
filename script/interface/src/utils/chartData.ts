import type { DashboardChart } from "../types";
import { toNumber, type Row } from "./drillDown";

export interface ChartConfig {
  operation?: string | null;
  x?: string | null;
  y?: string | null;
  metric?: string | string[] | null;
  group_by?: string[] | null;
  aggregation?: unknown;
  limit?: number;
  sort?: unknown;
  drill_down?: { metric_column?: string };
  [key: string]: unknown;
}

export const chartConfig = (chart: DashboardChart): ChartConfig => chart.chart_config as ChartConfig;

export function rawChartData(chart: DashboardChart): Row[] {
  const data = chart.chart_data;
  if (Array.isArray(data)) return data as Row[];
  const nested = (data as { data?: unknown }).data;
  return Array.isArray(nested) ? (nested as Row[]) : [];
}

export function normalizeKey(key: unknown): string {
  return String(key ?? "")
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\s+/g, "_");
}

function formatDisplayText(value: unknown): string {
  return String(value ?? "")
    .replace(/[_-]/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/\s+/g, " ")
    .trim();
}

const SPECIAL_WORDS: Record<string, string> = {
  id: "ID",
  cpf: "CPF",
  cnpj: "CNPJ",
  cep: "CEP",
  qtd: "Quantidade",
  qtde: "Quantidade",
  rh: "RH",
  roi: "ROI",
  ctr: "CTR",
  cpc: "CPC",
  cpa: "CPA",
  sla: "SLA",
};

export { formatDisplayText };

export function formatColumnLabel(value: unknown): string {
  return formatDisplayText(value)
    .split(" ")
    .filter(Boolean)
    .map((word) => SPECIAL_WORDS[normalizeKey(word)] ?? `${word.slice(0, 1).toUpperCase()}${word.slice(1).toLowerCase()}`)
    .join(" ");
}

function findRealKey(data: Row[], wanted: string | null | undefined): string | null {
  const keys = Object.keys(data[0] ?? {});
  if (!wanted || keys.length === 0) return null;

  const normalized = normalizeKey(wanted);
  return keys.find((key) => key === wanted) ?? keys.find((key) => normalizeKey(key) === normalized) ?? keys.find((key) => normalizeKey(key).includes(normalized)) ?? null;
}

function isNumericLike(value: unknown): boolean {
  if (value === null || value === undefined || value === "") return false;
  if (typeof value === "number") return !Number.isNaN(value);
  const text = String(value).trim().replace(/\./g, "").replace(",", ".");
  return text !== "" && !Number.isNaN(Number(text));
}

function isMostlyNumeric(data: Row[], key: string | null): boolean {
  if (!key) return false;
  const sample = data
    .slice(0, 12)
    .map((row) => row[key])
    .filter((value) => value !== null && value !== undefined && value !== "");
  return sample.length > 0 && sample.filter(isNumericLike).length / sample.length >= 0.7;
}

function findCategoryKey(data: Row[], preferred: string | null | undefined, numericKey: string | null = null): string | null {
  const keys = Object.keys(data[0] ?? {});
  const real = findRealKey(data, preferred);
  if (real && real !== numericKey) return real;

  return keys.find((key) => key !== numericKey && !isMostlyNumeric(data, key)) ?? keys.find((key) => key !== numericKey) ?? real ?? keys[0] ?? null;
}

function findNumericKey(data: Row[], preferred: string | null | undefined, categoryKey: string | null = null, allowFallback = true): string | null {
  const keys = Object.keys(data[0] ?? {});
  const real = findRealKey(data, preferred);
  if (real && real !== categoryKey && isMostlyNumeric(data, real)) return real;
  if (!allowFallback) return null;

  return keys.find((key) => key !== categoryKey && isMostlyNumeric(data, key)) ?? keys.find((key) => key !== categoryKey) ?? real ?? null;
}

const looksLikeDateKey = (key: string) => ["data", "date", "dia", "mes", "ano", "periodo"].some((part) => normalizeKey(key).includes(part));

const METRIC_ALIASES = [
  ["clique", "cliques", "click", "clicks"],
  ["impressao", "impressoes", "impression", "impressions"],
  ["conversao", "conversoes", "conversion", "conversions"],
  ["receita", "faturamento", "revenue"],
  ["investimento", "gasto", "custo", "spend", "cost"],
  ["venda", "vendas", "sales"],
  ["quantidade", "qtd", "volume"],
];

function titleMentionsMetric(title: string, metric: string): boolean {
  if (!title || !metric) return false;
  const t = normalizeKey(title);
  const m = normalizeKey(metric);
  if (t.includes(m)) return true;
  return METRIC_ALIASES.some((group) => group.some((alias) => m.includes(alias)) && group.some((alias) => t.includes(alias)));
}

export interface ChartKeys {
  xKey: string | null;
  yKey: string | null;
}

export function getChartKeys(data: Row[], chart: DashboardChart): ChartKeys {
  const keys = Object.keys(data[0] ?? {});
  if (keys.length === 0) return { xKey: null, yKey: null };

  const config = chartConfig(chart);
  const type = chart.chart_type;
  const operation = config.operation;
  const metric = Array.isArray(config.metric) ? config.metric[0] : config.metric;
  const configX = config.x ?? config.group_by?.[0];
  const configY = config.y ?? metric;

  if (type === "table" || operation === "table") return { xKey: keys[0], yKey: keys[1] ?? keys[0] };

  if (type === "scatter" || operation === "scatter") {
    const numeric = keys.filter((key) => isMostlyNumeric(data, key));
    let xKey = findRealKey(data, configX);
    let yKey = findRealKey(data, configY);
    if (!xKey || !isMostlyNumeric(data, xKey)) xKey = numeric[0] ?? null;
    if (!yKey || yKey === xKey || !isMostlyNumeric(data, yKey)) yKey = numeric.find((key) => key !== xKey) ?? null;
    return { xKey, yKey };
  }

  if (operation === "count" || configY === "count") {
    const yKey =
      ["count", "quantidade", "total", "qtd"].map((name) => findRealKey(data, name)).find(Boolean) ??
      keys.find((key) => isMostlyNumeric(data, key)) ??
      null;
    return { xKey: findCategoryKey(data, configX, yKey), yKey };
  }

  let yKey = findNumericKey(data, configY, null, true);
  let xKey = findCategoryKey(data, configX, yKey);

  if (type === "horizontal_bar") {
    yKey = findNumericKey(data, configY, null, false) ?? yKey;
    xKey = findCategoryKey(data, configX, yKey);
  }

  if (yKey && chart.title && !titleMentionsMetric(chart.title, yKey)) {
    const fromTitle = keys.find((key) => isMostlyNumeric(data, key) && titleMentionsMetric(chart.title, key));
    if (fromTitle) yKey = fromTitle;
  }

  if (xKey && yKey && xKey === yKey) {
    xKey = keys.find((key) => key !== yKey && !isMostlyNumeric(data, key)) ?? keys.find((key) => key !== yKey) ?? null;
  }
  if (!xKey && operation === "time_groupby") xKey = keys.find(looksLikeDateKey) ?? findCategoryKey(data, configX, yKey);

  return { xKey, yKey };
}

/** The same rows with the value of `yKey` as a real number (the data may bring "1.234,5"). */
export function withNumericValues(data: Row[], yKey: string | null): Row[] {
  return yKey ? data.map((row) => ({ ...row, [yKey]: toNumber(row[yKey]) })) : data;
}

export function formatTooltipValue(value: unknown): string {
  return typeof value === "number" ? value.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) : String(value ?? "");
}
