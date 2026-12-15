/** Where to go after logging in. Only paths inside this site are allowed, e.g. "/tickets".
 *  A value like "//evil.com" or "https://evil.com" would send the user to another site
 *  (an "open redirect"), so anything else falls back to the ticket list. */
export function safeNext(next: unknown): string {
  return typeof next === "string" && next.startsWith("/") && !next.startsWith("//") ? next : "/tickets";
}
