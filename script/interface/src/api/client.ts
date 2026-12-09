import { translateApiMessage } from "../utils/apiErrors";
import { handleExpiredSession } from "../utils/session";

export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

export interface RequestOptions {
  json?: unknown;
  form?: FormData;
  query?: Query;
  /** false for public routes (login, sign up): no session refresh and no "session expired" handling. */
  auth?: boolean;
  /** true to ask without showing "session expired" when the answer is 401 (used to find out if someone is logged in). */
  silent?: boolean;
}

function messageOf(data: unknown, status: number): string {
  const fallback = translateApiMessage("", status);
  if (!data || typeof data !== "object") return fallback;
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string") return translateApiMessage(detail, status);
  if (Array.isArray(detail)) {
    const parts = detail.map((item) =>
      item && typeof item === "object" && "msg" in item ? translateApiMessage(String(item.msg), status) : "",
    );
    return [...new Set(parts.filter(Boolean))].join(" ") || fallback;
  }
  return fallback;
}

function url(path: string, query?: Query): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null) params.set(key, String(value));
  }
  const text = params.toString();
  return `${API_URL}${path}${text ? `?${text}` : ""}`;
}

async function send(method: string, path: string, options: RequestOptions): Promise<Response> {
  const headers: Record<string, string> = {};
  let body: BodyInit | undefined;
  if (options.form) {
    body = options.form;
  } else if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }
  try {
    return await fetch(url(path, options.query), { method, headers, body, credentials: "include" });
  } catch {
    throw new ApiError("Não foi possível conectar com a API. Verifique se ela está online e se o CORS está liberado.", 0);
  }
}

let refreshing: Promise<boolean> | null = null;

/** The refresh cookie works once, so concurrent 401s share a single refresh. */
function refreshSession(): Promise<boolean> {
  refreshing ??= send("POST", "/auth/refresh", {})
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

export async function request<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const auth = options.auth ?? true;
  let response = await send(method, path, options);

  if (response.status === 401 && auth && (await refreshSession())) {
    response = await send(method, path, options);
  }

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = messageOf(data, response.status);
    const rawDetail = data && typeof data === "object" ? (data as { detail?: unknown }).detail : null;
    if (response.status === 403 && auth && typeof rawDetail === "string" && rawDetail.startsWith("Account banned")) handleExpiredSession(message);
    if (response.status === 401 && auth && !options.silent) handleExpiredSession();
    throw new ApiError(message, response.status);
  }
  return data as T;
}

export const get = <T>(path: string, options?: RequestOptions) => request<T>("GET", path, options);
export const post = <T>(path: string, options?: RequestOptions) => request<T>("POST", path, options);
export const patch = <T>(path: string, options?: RequestOptions) => request<T>("PATCH", path, options);
export const del = <T>(path: string, options?: RequestOptions) => request<T>("DELETE", path, options);
