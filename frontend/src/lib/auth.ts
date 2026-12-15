// Login tokens: getting them from Django, storing them in cookies, and refreshing them.
// Used on the server only (proxy.ts and the /auth route handlers). The browser never sees
// a token: they live in httpOnly cookies, which page JavaScript can't read.
import "server-only";

import { createApiClient } from "@/api/client";

export const ACCESS_COOKIE = "deskflow_access";
export const REFRESH_COOKIE = "deskflow_refresh";

export type Tokens = { access: string; refresh: string };

// A client without a login, for the two token endpoints.
const publicApi = createApiClient();

/** Username + password -> tokens, or null if Django says the login is wrong. */
export async function obtainTokens(username: string, password: string): Promise<Tokens | null> {
  const { data } = await publicApi.POST("/api/auth/token/", { body: { username, password } });
  return data ? { access: data.access, refresh: data.refresh } : null;
}

/** Refresh token -> a new pair (Django rotates the refresh token too), or null if it expired. */
export async function refreshTokens(refresh: string): Promise<Tokens | null> {
  const { data } = await publicApi.POST("/api/auth/token/refresh/", { body: { refresh } });
  // ROTATE_REFRESH_TOKENS is on in Django, so a new refresh token comes back as well.
  const newRefresh = (data as { refresh?: string } | undefined)?.refresh ?? refresh;
  return data ? { access: data.access, refresh: newRefresh } : null;
}

/** When a JWT expires (seconds since 1970), read from its middle part. Not a security check:
 *  Django verifies the signature on every request; this only decides when to refresh. */
export function tokenExpiry(token: string): number | null {
  try {
    const payload = JSON.parse(Buffer.from(token.split(".")[1] ?? "", "base64url").toString());
    return typeof payload.exp === "number" ? payload.exp : null;
  } catch {
    return null;
  }
}

/** True if the token is missing, unreadable, or expires within the next 30 seconds. */
export function needsRefresh(token: string | undefined): boolean {
  const exp = token ? tokenExpiry(token) : null;
  return exp === null || exp - Date.now() / 1000 < 30;
}

/** Cookie settings: httpOnly (no JavaScript access), sent only to this site, HTTPS-only in
 *  production, and expiring together with the token inside it. */
export function cookieOptions(token: string) {
  const exp = tokenExpiry(token);
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
    ...(exp ? { expires: new Date(exp * 1000) } : {}),
  };
}

/** Anything with a cookie jar: the cookies() store in route handlers, or a proxy response. */
type CookieJar = {
  set: (name: string, value: string, options: ReturnType<typeof cookieOptions>) => unknown;
  delete: (name: string) => unknown;
};

export function saveTokens(jar: CookieJar, tokens: Tokens) {
  jar.set(ACCESS_COOKIE, tokens.access, cookieOptions(tokens.access));
  jar.set(REFRESH_COOKIE, tokens.refresh, cookieOptions(tokens.refresh));
}

export function clearTokens(jar: CookieJar) {
  jar.delete(ACCESS_COOKIE);
  jar.delete(REFRESH_COOKIE);
}
