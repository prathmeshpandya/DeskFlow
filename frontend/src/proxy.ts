// Runs before every page request (Next.js 16 calls this "proxy"; it used to be "middleware").
//
// Its one job: make sure a valid access token is present before a page renders.
//   - No refresh token at all          -> send the visitor to /login
//   - Access token fine                -> continue
//   - Access token expired or missing  -> trade the refresh token for new tokens, then continue
// Pages can't set cookies while they render, which is why the refresh happens here.
// This is only a convenience check: Django still verifies the token on every API call.
import { NextResponse, type NextRequest } from "next/server";

import { ACCESS_COOKIE, REFRESH_COOKIE, clearTokens, needsRefresh, refreshTokens, saveTokens } from "@/lib/auth";

export async function proxy(request: NextRequest) {
  const access = request.cookies.get(ACCESS_COOKIE)?.value;
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;

  if (!needsRefresh(access)) {
    return NextResponse.next();
  }
  if (!refresh) {
    return redirectToLogin(request);
  }

  const tokens = await refreshTokens(refresh);
  if (!tokens) {
    // The refresh token expired too (after a day): log in again.
    const response = redirectToLogin(request);
    clearTokens(response.cookies);
    return response;
  }

  // 1. Put the new tokens into THIS request, so the page rendering right now uses them.
  request.cookies.set(ACCESS_COOKIE, tokens.access);
  request.cookies.set(REFRESH_COOKIE, tokens.refresh);
  const response = NextResponse.next({ request: { headers: request.headers } });
  // 2. Send them back to the browser, so the NEXT requests have them too.
  saveTokens(response.cookies, tokens);
  return response;
}

function redirectToLogin(request: NextRequest) {
  const url = new URL("/login", request.url);
  url.searchParams.set("next", request.nextUrl.pathname); // come back here after logging in
  return NextResponse.redirect(url);
}

export const config = {
  // Run on every page EXCEPT: the login page, the /auth login/logout handlers, Next.js's own
  // files (/_next/...), and files with an extension such as favicon.ico.
  matcher: ["/((?!login|auth/|_next/|.*\\..*).*)"],
};
