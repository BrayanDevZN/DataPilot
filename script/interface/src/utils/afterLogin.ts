/** Where to go after logging in: the page the person tried to open (a share link, for example) before being asked to log in. */

const KEY = "datapilot:after-login";
const DEFAULT = "/home";

export function rememberDestination(path: string): void {
  // only pages of this site, never an address typed by someone else
  if (path.startsWith("/") && !path.startsWith("//") && path !== "/") sessionStorage.setItem(KEY, path);
}

let lastTaken: { path: string; at: number } | null = null;

/**
 * The remembered page (used once) or the home page. A second call right after the first gets the same answer,
 * because the login handler and the "already logged in" effect of the page both ask when a login ends.
 */
export function takeDestination(): string {
  const path = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  if (path) {
    lastTaken = { path, at: Date.now() };
    return path;
  }
  return lastTaken && Date.now() - lastTaken.at < 3000 ? lastTaken.path : DEFAULT;
}
