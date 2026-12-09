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

export interface DatabaseConnection {
  host: string;
  port: string;
  database: string;
  username: string;
  password: string;
}

export const emptyConnection = (): DatabaseConnection => ({ host: "", port: "5432", database: "", username: "", password: "" });

/** The url the backend wants: only PostgreSQL, through asyncpg. */
export function buildDatabaseUrl({ host, port, database, username, password }: DatabaseConnection): string {
  const auth = username || password ? `${encodeURIComponent(username)}:${encodeURIComponent(password)}@` : "";
  return `postgresql+asyncpg://${auth}${host.trim()}${port.trim() ? `:${port.trim()}` : ""}/${encodeURIComponent(database.trim())}`;
}

export function parseDatabaseUrl(url: unknown): DatabaseConnection {
  try {
    const parsed = new URL(String(url).replace(/^postgresql\+asyncpg:/, "postgresql:"));
    return {
      host: parsed.hostname,
      port: parsed.port || "5432",
      database: decodeURIComponent(parsed.pathname.replace(/^\//, "")),
      username: decodeURIComponent(parsed.username),
      password: decodeURIComponent(parsed.password),
    };
  } catch {
    return emptyConnection();
  }
}

export interface SqlSourceInput {
  connection: DatabaseConnection;
  query: string;
  refreshIntervalDays: number | null;
}

export async function createSqlDataSource(name: string, input: SqlSourceInput): Promise<DataSource> {
  const response = await post<{ data_source: DataSource }>("/data-sources/sql", {
    json: { name, database_url: buildDatabaseUrl(input.connection), query: input.query, refresh_interval_days: input.refreshIntervalDays },
  });
  return response.data_source;
}

export async function updateSqlDataSource(id: number, input: SqlSourceInput): Promise<DataSource> {
  const response = await patch<{ data_source: DataSource }>("/data-sources/sql", {
    query: { data_source_id: id },
    json: { database_url: buildDatabaseUrl(input.connection), query: input.query, refresh_interval_days: input.refreshIntervalDays },
  });
  return response.data_source;
}

/** Runs the query again (the saved one, or `query`, saved only with `save`) and replaces the data of the source. */
export async function executeSqlDataSource(id: number, query?: string, save = false): Promise<DataSource> {
  const response = await post<{ data_source: DataSource }>("/data-sources/sql/execute", {
    query: { data_source_id: id },
    json: { query: query || null, save_query: save },
  });
  return response.data_source;
}
