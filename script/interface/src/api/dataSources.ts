import { del, get, patch, post } from "./client";
import type { Dashboard, DataSource } from "../types";

export async function getDataSources(): Promise<DataSource[]> {
  return (await get<{ data_sources: DataSource[] }>("/data-sources/", { query: { limit: 1000 } })).data_sources;
}

export async function getDataSource(id: number): Promise<DataSource> {
  return (await get<{ data_source: DataSource }>(`/data-sources/${id}`)).data_source;
}

export async function getLinkedDashboards(id: number): Promise<Dashboard[]> {
  return (await get<{ dashboards: Dashboard[] }>("/data-sources/linked-dashboards", { query: { data_source_id: id } })).dashboards;
}

function fileForm(file: File, name?: string): FormData {
  const form = new FormData();
  if (name) form.append("name", name);
  form.append("file", file);
  return form;
}

export async function createFileDataSource(name: string, file: File): Promise<DataSource> {
  return (await post<{ data_source: DataSource }>("/data-sources/file", { form: fileForm(file, name) })).data_source;
}

export async function replaceDataSourceFile(id: number, file: File, name?: string): Promise<DataSource> {
  const response = await patch<{ data_source: DataSource }>("/data-sources/file", {
    query: { data_source_id: id },
    form: fileForm(file, name),
  });
  return response.data_source;
}

export interface DataSourceChanges {
  name?: string;
  refresh_interval_days?: number | null;
}

export async function updateDataSource(id: number, changes: DataSourceChanges): Promise<DataSource> {
  return (await patch<{ data_source: DataSource }>("/data-sources/", { query: { data_source_id: id }, json: changes })).data_source;
}

export const deleteDataSource = (id: number) => del<{ deleted: boolean }>("/data-sources/", { query: { data_source_id: id } });
