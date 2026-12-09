import { del, get, patch, post } from "./client";
import type { ChartSettings, Dashboard, DashboardChart, ItemList, SharedDashboard } from "../types";

export interface DashboardDetail extends Dashboard {
  charts: DashboardChart[];
  chart_settings: ChartSettings[];
  /** "owner", or the permission another user shared. Missing on a dashboard that was just generated (always the owner). */
  access?: "owner" | "read" | "edit" | "full";
}

/** A chart as the agent builds it, before it is saved. */
interface AgentChart {
  id: string;
  title: string;
  chart_type: string;
  operation: string | null;
  x: string | null;
  y: string | null;
  metric: string[] | null;
  group_by: string[] | null;
  aggregation: string | null;
  reason: string;
  data: unknown[];
}

interface AgentDashboard {
  analysis_id: string;
  user_order: string | null;
  charts: AgentChart[];
  engine: "polars" | "spark";
}

export async function getDashboards(): Promise<Dashboard[]> {
  return (await get<ItemList<Dashboard>>("/dashboards/", { query: { limit: 1000 } })).items;
}

export async function getSharedDashboards(): Promise<SharedDashboard[]> {
  return (await get<ItemList<SharedDashboard>>("/dashboards/shared")).items;
}

export const getDashboard = (id: number) => get<DashboardDetail>(`/dashboards/${id}`);

export const updateDashboard = (id: number, changes: Partial<Pick<Dashboard, "title" | "prompt" | "ai_suggestion" | "is_outdated">>) =>
  patch<Dashboard>("/dashboards/", { query: { dashboard_id: id }, json: changes });

export const deleteDashboard = (id: number) => del<{ deleted: boolean }>("/dashboards/", { query: { dashboard_id: id } });

export interface ChartSettingsInput {
  dashboard_id: number;
  chart_id?: number | null;
  chart_color?: string;
  chart_background?: string;
  x_axis_text_color?: string;
  y_axis_text_color?: string;
  grid_color?: string;
  grid_style?: string;
  bar_style?: string;
  pie_colors?: string[];
  show_legend?: boolean;
}

/** Creates the settings of a chart (or the dashboard default, with no chart) or replaces the ones it has. */
export const saveChartSettings = (settings: ChartSettingsInput) => post<ChartSettings>("/dashboard-chart-settings/", { json: settings });

const SUMMARY_QUESTION = "Faça uma análise resumida deste dashboard, com os principais achados e sugestões práticas.";

async function analyze(prompt: string, dataSourceId: number): Promise<AgentDashboard> {
  const form = new FormData();
  form.append("data_source_id", String(dataSourceId));
  if (prompt.trim()) form.append("prompt", prompt);
  return post<AgentDashboard>("/agents/dashboard", { form });
}

async function summarize(result: AgentDashboard): Promise<string | null> {
  try {
    const answer = await post<{ output: string }>("/agents/analysis", { json: { analysis_id: result.analysis_id, question: SUMMARY_QUESTION } });
    return answer.output;
  } catch {
    return null; // the dashboard is worth having without the written analysis
  }
}

function saveCharts(dashboardId: number, charts: AgentChart[]): Promise<DashboardChart[]> {
  return Promise.all(
    charts.map((chart) =>
      post<DashboardChart>("/dashboard-charts/", {
        json: {
          dashboard_id: dashboardId,
          chart_type: chart.chart_type,
          title: chart.title,
          chart_data: chart.data,
          chart_config: {
            operation: chart.operation,
            x: chart.x,
            y: chart.y,
            metric: chart.metric,
            group_by: chart.group_by,
            aggregation: chart.aggregation,
            reason: chart.reason,
          },
        },
      }),
    ),
  );
}

export interface GenerateInput {
  title: string;
  prompt: string;
  dataSourceId: number;
  onStatus?: (message: string) => void;
}

/** Asks the agents for the charts, saves the dashboard with them and writes a short analysis. */
export async function generateDashboard({ title, prompt, dataSourceId, onStatus }: GenerateInput): Promise<DashboardDetail> {
  onStatus?.("Analisando os dados e planejando os gráficos...");
  const result = await analyze(prompt, dataSourceId);

  onStatus?.("Salvando o dashboard...");
  const dashboard = await post<Dashboard>("/dashboards/", { json: { title, prompt, data_source_id: dataSourceId } });
  try {
    const charts = await saveCharts(dashboard.id, result.charts);

    onStatus?.("Escrevendo a análise...");
    const aiSuggestion = await summarize(result);
    const saved = aiSuggestion ? await updateDashboard(dashboard.id, { ai_suggestion: aiSuggestion }) : dashboard;

    return { ...saved, charts, chart_settings: [] };
  } catch (error) {
    await deleteDashboard(dashboard.id).catch(() => undefined); // do not leave a half-made dashboard behind
    throw error;
  }
}

/** Builds the charts again from the current data of the source and replaces the old ones. */
export async function refreshDashboard(
  dashboard: Dashboard,
  prompt?: string,
  onStatus?: (message: string) => void,
): Promise<DashboardDetail> {
  if (dashboard.data_source_id === null) throw new Error("Este dashboard não está ligado a uma fonte de dados.");

  const newPrompt = prompt ?? dashboard.prompt;
  onStatus?.("Analisando os dados e planejando os gráficos...");
  const result = await analyze(newPrompt, dashboard.data_source_id);
  onStatus?.("Escrevendo a análise...");
  const aiSuggestion = await summarize(result);

  onStatus?.("Salvando os gráficos...");
  const current = await getDashboard(dashboard.id);
  await Promise.all(current.charts.map((chart) => del("/dashboard-charts/", { query: { chart_id: chart.id } })));
  const charts = await saveCharts(dashboard.id, result.charts);
  const saved = await updateDashboard(dashboard.id, { prompt: newPrompt, ai_suggestion: aiSuggestion, is_outdated: false });

  return { ...saved, charts, chart_settings: current.chart_settings };
}
