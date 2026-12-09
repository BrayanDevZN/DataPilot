import { post } from "./client";
import type { LoginResponse } from "../types";

/** The Google client id of the app; without it the "Continue with Google" button is not shown. */
export const GOOGLE_CLIENT_ID: string = (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? "").trim();

/**
 * Logs in (or creates the account) with the ID token Google gave the browser.
 * With intent "register" an e-mail that already has an account is refused instead of logged in.
 */
export const loginWithGoogle = (credential: string, intent: "login" | "register" | "owner" = "login") =>
  post<LoginResponse>("/auth/google", { json: { credential, intent }, auth: false });
