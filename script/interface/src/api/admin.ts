import { del, get, patch, post } from "./client";
import type { AdminDashboardRow, AdminStats, AdminUserRow, ItemList, LoginResponse, Role } from "../types";
import type { SignUpData } from "./auth";

export interface Page<T> {
  items: T[];
  total: number;
}

export interface UserFilters {
  search?: string;
  role?: Role | "";
  banned?: boolean | null;
  limit: number;
  offset: number;
}

/** True while no owner exists, so the owner can still sign up. */
export const isAdminSignupOpen = async () => (await get<{ available: boolean }>("/admin/bootstrap", { auth: false, silent: true })).available;

/** Makes the owner (the same data and e-mail code of a normal sign up). */
export const createFirstAdmin = (data: SignUpData) => post<LoginResponse>("/admin/bootstrap", { json: data, auth: false });

export const getAdminStats = () => get<AdminStats>("/admin/stats");

export async function getAdminUsers({ search, role, banned, limit, offset }: UserFilters): Promise<Page<AdminUserRow>> {
  const list = await get<ItemList<AdminUserRow>>("/admin/users", { query: { search: search || undefined, role: role || undefined, banned: banned ?? undefined, limit, offset } });
  return { items: list.items, total: list.count };
}

export const getAdminUser = (id: number) => get<AdminUserRow>(`/admin/users/${id}`);

export const updateAdminUser = (id: number, changes: { role?: Role; name?: string; username?: string }) => patch<AdminUserRow>(`/admin/users/${id}`, { json: changes });

export const banUser = (id: number, reason: string) => post<AdminUserRow>(`/admin/users/${id}/ban`, { json: { reason: reason.trim() || null } });

export const sendNotification = (message: string, target: { userIds: number[] } | { everyone: true }) =>
  post<{ sent: number }>("/admin/notifications", { json: { message, user_ids: "userIds" in target ? target.userIds : [], everyone: "everyone" in target } });

export const unbanUser = (id: number) => post<AdminUserRow>(`/admin/users/${id}/unban`);

export const deleteAdminUser = (id: number) => del<{ deleted: boolean }>(`/admin/users/${id}`);

export async function getAdminDashboards(params: { search?: string; userId?: number | null; limit: number; offset: number }): Promise<Page<AdminDashboardRow>> {
  const list = await get<ItemList<AdminDashboardRow>>("/admin/dashboards", { query: { search: params.search || undefined, user_id: params.userId ?? undefined, limit: params.limit, offset: params.offset } });
  return { items: list.items, total: list.count };
}

export const renameAdminDashboard = (id: number, title: string) => patch<AdminDashboardRow>(`/admin/dashboards/${id}`, { json: { title } });

export const deleteAdminDashboard = (id: number) => del<{ deleted: boolean }>(`/admin/dashboards/${id}`);
