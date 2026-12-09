import type { ChartSettings } from "../types";

export const DEFAULT_PIE_COLORS = [
  "#6d5ce8", "#38bdd8", "#34c3a0", "#f2b84b", "#e8628f", "#9a7bf0",
  "#4f8df0", "#7ccf7a", "#f08a5d", "#2aa5a5", "#8c93b8", "#c065d8",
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
  chartColor: "#6d5ce8",
  chartBackground: "#f7f6ff",
  xAxisTextColor: "#1e1b3a",
  yAxisTextColor: "#1e1b3a",
  gridColor: "#dcdaf0",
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
