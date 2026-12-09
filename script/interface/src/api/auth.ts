import { del, get, patch, post } from "./client";
import type { Gender, LoginResponse, User } from "../types";

export interface SignUpData {
  name: string;
  username: string;
  email: string;
  password: string;
  age: number;
  gender: Gender | string;
  code: string;
  profile_image?: string | null;
  auth2?: boolean;
}

export type UserChanges = Partial<Pick<User, "name" | "username" | "email" | "age" | "gender" | "profile_image" | "auth2">> & {
  password?: string;
};

export interface CodeSent {
  sent: boolean;
  type: "create_account" | "change_password" | "auth2";
  email: string;
  expires_in: number;
}

export const login = (identifier: string, password: string, code?: string) =>
  post<LoginResponse>("/auth/", { json: { identifier, password, ...(code ? { code } : {}) }, auth: false });

export const logout = () => post<{ logged_out: boolean }>("/auth/logout", { auth: false });

/** The probe that tells if someone is logged in: a 401 here is not an error to show. */
export const getMe = () => get<User>("/users/", { silent: true });

export const createUser = (data: SignUpData) => post<LoginResponse>("/users/", { json: data, auth: false });

export const updateMe = (changes: UserChanges) => patch<User>("/users/", { json: changes });

export const deleteMe = () => del<{ deleted: boolean; id: number | null }>("/users/");

export const sendCreateCode = (email: string) => post<CodeSent>("/sender/create-account", { json: { email }, auth: false });

export const sendPasswordCode = (email: string) => post<CodeSent>("/sender/change-password", { json: { email }, auth: false });

/** Emails the two-factor code to the account that just answered "required auth2" at the login. */
export const sendAuth2Code = () => post<CodeSent>("/sender/auth2", { auth: false });

export const resetPassword = (email: string, code: string, password: string) =>
  post<{ reset: boolean }>("/users/reset-password", { json: { email, code, password }, auth: false });
