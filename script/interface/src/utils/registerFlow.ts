/** Data kept between the steps of sign up and password recovery. Cleared when the tab closes. */

export interface RegisterData {
  name: string;
  username: string;
  email: string;
  age: number;
  gender: string;
  password: string;
}

const REGISTER_KEY = "register_data";
const RESET_KEY = "reset_email";
const ADMIN_KEY = "register_admin";

/** The sign up that is in progress makes the first administrator (the /register/admin page). */
export const setAdminSignup = (admin: boolean) => (admin ? sessionStorage.setItem(ADMIN_KEY, "1") : sessionStorage.removeItem(ADMIN_KEY));
export const isAdminSignup = () => sessionStorage.getItem(ADMIN_KEY) === "1";

export function saveRegisterData(data: RegisterData): void {
  sessionStorage.setItem(REGISTER_KEY, JSON.stringify(data));
}

export function getRegisterData(): RegisterData | null {
  const data = sessionStorage.getItem(REGISTER_KEY);
  return data ? (JSON.parse(data) as RegisterData) : null;
}

export function removeRegisterData(): void {
  sessionStorage.removeItem(REGISTER_KEY);
}

export function saveResetEmail(email: string): void {
  sessionStorage.setItem(RESET_KEY, email);
}

export function getResetEmail(): string | null {
  return sessionStorage.getItem(RESET_KEY);
}

export function removeResetEmail(): void {
  sessionStorage.removeItem(RESET_KEY);
}
