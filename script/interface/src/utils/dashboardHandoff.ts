import type { DashboardDetail } from "../api/dashboards";

const KEY = "datapilot_created_dashboard";
const FRESH_MS = 120_000;

/** Keeps the dashboard that was just generated so the page that opens next does not have to fetch it again. */
export function saveCreatedDashboardHandoff(dashboard: DashboardDetail): void {
  sessionStorage.setItem(KEY, JSON.stringify({ dashboard_id: dashboard.id, dashboard, created_at: Date.now() }));
}

export function takeCreatedDashboardHandoff(dashboardId: number): DashboardDetail | null {
  const raw = sessionStorage.getItem(KEY);
  if (!raw || !dashboardId) return null;

  try {
    const saved = JSON.parse(raw) as { dashboard_id: number; dashboard: DashboardDetail; created_at: number };
    if (Date.now() - saved.created_at >= FRESH_MS || saved.dashboard_id !== dashboardId) return null;
    sessionStorage.removeItem(KEY);
    return saved.dashboard;
  } catch {
    sessionStorage.removeItem(KEY);
    return null;
  }
}
