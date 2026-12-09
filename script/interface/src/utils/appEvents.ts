/** Small events the layout, the sidebar and the pages use to ask each other for things (open a modal, reload a list). */

export type AppEvent = "open-chat-modal" | "open-dashboard-modal" | "open-notifications-modal" | "collaborations-updated";

export function emit(name: AppEvent): void {
  window.dispatchEvent(new Event(name));
}

/** Calls `handler` on every `name`; returns the function that stops listening. */
export function listen(name: AppEvent, handler: () => void): () => void {
  window.addEventListener(name, handler);
  return () => window.removeEventListener(name, handler);
}

const NOTIFICATIONS_LOADED = "notifications-loaded";

export function emitUnreadNotifications(unreadCount: number): void {
  window.dispatchEvent(new CustomEvent<{ unreadCount: number }>(NOTIFICATIONS_LOADED, { detail: { unreadCount } }));
}

export function listenUnreadNotifications(handler: (unreadCount: number) => void): () => void {
  const listener = (event: Event) => handler((event as CustomEvent<{ unreadCount?: number }>).detail?.unreadCount ?? 0);
  window.addEventListener(NOTIFICATIONS_LOADED, listener);
  return () => window.removeEventListener(NOTIFICATIONS_LOADED, listener);
}
