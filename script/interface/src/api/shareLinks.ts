import { del, get, post } from "./client";
import type { Collaboration, ItemList, Permission, ShareLink, ShareLinkPreview } from "../types";

export type LinkLifetime = 1 | 7 | 30 | null;

export async function getShareLinks(dashboardId: number): Promise<ShareLink[]> {
  return (await get<ItemList<ShareLink>>("/dashboard-share-links/", { query: { dashboard_id: dashboardId } })).items;
}

export const createShareLink = (dashboardId: number, permission: Permission, expiresInDays: LinkLifetime) =>
  post<ShareLink>("/dashboard-share-links/", { json: { dashboard_id: dashboardId, permission, expires_in_days: expiresInDays } });

export const revokeShareLink = (id: number) => del<{ deleted: boolean }>("/dashboard-share-links/", { query: { link_id: id } });

export const previewShareLink = (token: string) => get<ShareLinkPreview>("/dashboard-share-links/preview", { query: { token } });

export const joinShareLink = (token: string) =>
  post<Collaboration & { already_had_access: boolean }>("/dashboard-share-links/join", { json: { token } });

/** The address that opens the link in this site. */
export const shareLinkUrl = (token: string) => `${window.location.origin}/join/${token}`;

/** True while the link still works. */
export const isLinkActive = (link: ShareLink) => link.expires_at === null || new Date(`${link.expires_at}Z`).getTime() > Date.now();
