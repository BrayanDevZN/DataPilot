import { ApiError, del, get, patch, post } from "./client";
import type { Collaboration, ItemList, Notification, Permission, PublicUser } from "../types";

const LIMIT = 1000;

export async function getNotifications(): Promise<Notification[]> {
  return (await get<ItemList<Notification>>("/collaboration-notifications/", { query: { limit: LIMIT } })).items;
}

export const markNotificationRead = (id: number) =>
  patch<Notification>("/collaboration-notifications/", { query: { notification_id: id }, json: { is_read: true } });

export const markAllNotificationsRead = () => patch<{ updated: number }>("/collaboration-notifications/read-all");

export async function getCollaborations(dashboardId?: number): Promise<Collaboration[]> {
  return (await get<ItemList<Collaboration>>("/dashboard-collaborations/", { query: { dashboard_id: dashboardId, limit: LIMIT } })).items;
}

export const shareDashboard = (dashboardId: number, collaboratorUserId: number, permission: Permission) =>
  post<Collaboration>("/dashboard-collaborations/", {
    json: { dashboard_id: dashboardId, collaborator_user_id: collaboratorUserId, permission },
  });

export const updateCollaboration = (id: number, permission: Permission) =>
  patch<Collaboration>("/dashboard-collaborations/", { query: { collaboration_id: id }, json: { permission } });

export const deleteCollaboration = (id: number) => del<{ deleted: boolean }>("/dashboard-collaborations/", { query: { collaboration_id: id } });

export const respondInvitation = (id: number, response: "accepted" | "declined") =>
  post<Collaboration>("/dashboard-collaborations/respond", { query: { collaboration_id: id }, json: { response } });

/** Finds another user by the exact username; null when there is none. */
export async function lookupUser(username: string): Promise<PublicUser | null> {
  try {
    return await get<PublicUser>("/users/lookup", { query: { username }, silent: true });
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}
