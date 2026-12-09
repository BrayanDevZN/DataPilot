import toast from "react-hot-toast";

let handling = false;

/** The session is over (access and refresh both refused): tell the user and go back to the login. */
export function handleExpiredSession(message = "Sua sessão expirou. Faça login novamente."): void {
  if (handling) return;
  handling = true;
  toast.error(message);
  window.setTimeout(() => window.location.assign("/"), 900);
}
