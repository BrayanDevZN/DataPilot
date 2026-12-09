import type { ChartSettings } from "../types";

export const DEFAULT_PIE_COLORS = [
  "#4f46e5", "#06b6d4", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6",
  "#ec4899", "#84cc16", "#f97316", "#14b8a6", "#64748b", "#0ea5e9",
];

/** The look of a chart, as the page uses it. */
export interface Look {
  chartColor: string;
  chartBackground: string;
  xAxisTextColor: string;
  yAxisTextColor: string;
  gridColor: string;
  gridStyle: string;
  barStyle: string;
  pieColors: string[];
  showLegend: boolean;
}

export const DEFAULT_LOOK: Look = {
  chartColor: "#4f46e5",
  chartBackground: "#f8fafc",
  xAxisTextColor: "#0f172a",
  yAxisTextColor: "#0f172a",
  gridColor: "#cbd5e1",
  gridStyle: "3 3",
  barStyle: "rounded",
  pieColors: DEFAULT_PIE_COLORS,
  showLegend: true,
};

export function toLook(settings: Partial<ChartSettings> | undefined, base: Look = DEFAULT_LOOK): Look {
  if (!settings) return base;
  return {
    chartColor: settings.chart_color || base.chartColor,
    chartBackground: settings.chart_background || base.chartBackground,
    xAxisTextColor: settings.x_axis_text_color || base.xAxisTextColor,
    yAxisTextColor: settings.y_axis_text_color || base.yAxisTextColor,
    gridColor: settings.grid_color || base.gridColor,
    gridStyle: settings.grid_style || base.gridStyle,
    barStyle: settings.bar_style || base.barStyle,
    pieColors: settings.pie_colors?.length ? settings.pie_colors : base.pieColors,
    showLegend: settings.show_legend ?? base.showLegend,
  };
}

export const pieColor = (look: Look, index: number) => look.pieColors[index % look.pieColors.length] ?? DEFAULT_PIE_COLORS[index % DEFAULT_PIE_COLORS.length];
