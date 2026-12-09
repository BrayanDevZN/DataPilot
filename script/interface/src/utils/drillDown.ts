export type Row = Record<string, unknown>;

export interface HierarchyLevel {
  column: string;
  label: string;
}

export interface DrillStep {
  column: string;
  value: string;
}

export interface DrillConfig {
  enabled: boolean;
  rows: Row[];
  hierarchy: HierarchyLevel[];
}

interface AggregateInput {
  rows: Row[];
  hierarchy: HierarchyLevel[];
  path: DrillStep[];
  yKey: string | null;
  sourceYKey: string | null;
  aggregation: unknown;
  operation: unknown;
  limit?: number;
  sort?: unknown;
}

const DRILLABLE = new Set(["bar", "horizontal_bar", "line", "area", "pie", "donut", "scatter"]);
const DISABLED: DrillConfig = { enabled: false, rows: [], hierarchy: [] };

export function normalizeDrillKey(value: unknown): string {
  return String(value || "")
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

export function toNumber(value: unknown): number {
  if (typeof value === "number") return Number.isNaN(value) ? 0 : value;
  const parsed = Number(String(value ?? "").trim().replace(/\./g, "").replace(",", "."));
  return Number.isNaN(parsed) ? 0 : parsed;
}

function toHierarchy(entries: unknown, rows: Row[]): HierarchyLevel[] {
  if (!Array.isArray(entries)) return [];
  const keys = Object.keys(rows[0] ?? {});

  return entries.flatMap((entry: string | { column?: string; label?: string } | null) => {
    if (!entry) return [];
    const wanted = typeof entry === "string" ? entry : entry.column;
    const column = keys.find((key) => normalizeDrillKey(key) === normalizeDrillKey(wanted));
    if (!column) return [];
    return [{ column, label: (typeof entry === "string" ? entry : entry.label) || column }];
  });
}

/** Drill-down is opt-in: the chart config must say `drill_down.enabled` and give a hierarchy that starts at the x axis. */
export function getDrillConfig(chartType: string, config: Record<string, unknown>, rawData: Row[], xKey: string | null): DrillConfig {
  if (!DRILLABLE.has(chartType)) return DISABLED;

  const drill = (config.drill_down ?? {}) as { enabled?: boolean; rows?: Row[]; hierarchy?: unknown };
  if (drill.enabled !== true) return DISABLED;

  const rows = Array.isArray(drill.rows) ? drill.rows : rawData;
  const hierarchy = toHierarchy(drill.hierarchy ?? config.drill_down_hierarchy, rows);

  if (hierarchy.length >= 2 && normalizeDrillKey(hierarchy[0].column) === normalizeDrillKey(xKey)) {
    return { enabled: true, rows, hierarchy };
  }
  return DISABLED;
}

export function aggregateDrillRows({ rows, hierarchy, path, yKey, sourceYKey, aggregation, operation, limit = 20, sort = "desc" }: AggregateInput): Row[] {
  if (!rows.length || !hierarchy.length) return [];

  const column = hierarchy[Math.min(path.length, hierarchy.length - 1)]?.column;
  if (!column) return [];

  const outputKey = yKey || "Quantidade";
  const method = Array.isArray(aggregation) ? aggregation[0] : aggregation;
  const counting = operation === "count" || method === "count" || !sourceYKey;
  const groups = new Map<string, { total: number; values: number[] }>();

  rows
    .filter((row) => path.every((step) => String(row[step.column] ?? "") === step.value))
    .forEach((row) => {
      const raw = row[column];
      const label = raw === null || raw === undefined || raw === "" ? "Sem valor" : String(raw);
      const group = groups.get(label) ?? { total: 0, values: [] };

      if (counting) {
        group.total += 1;
      } else {
        const value = toNumber(row[sourceYKey]);
        group.total += value;
        group.values.push(value);
      }
      groups.set(label, group);
    });

  let data = [...groups.entries()].map(([label, group]) => {
    const sorted = [...group.values].sort((a, b) => a - b);
    let value = group.total;

    if (sorted.length) {
      if (method === "mean") value = group.total / sorted.length;
      else if (method === "max") value = sorted[sorted.length - 1];
      else if (method === "min") value = sorted[0];
      else if (method === "median") value = sorted[Math.floor(sorted.length / 2)];
    }
    return { [column]: label, [outputKey]: value };
  });

  if (sort === "asc" || sort === "desc") {
    data = data.sort((a, b) => (sort === "asc" ? 1 : -1) * (toNumber(a[outputKey]) - toNumber(b[outputKey])));
  }
  return data.slice(0, Math.max(1, Math.min(Number(limit) || 20, 100)));
}

export function canDrillDeeper(hierarchy: HierarchyLevel[], path: DrillStep[]): boolean {
  return path.length < hierarchy.length - 1;
}
