// POST /auth/logout: delete the token cookies and go to the login page.
// POST (not GET) so that a link or an image on another site can't log you out.
import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { clearTokens } from "@/lib/auth";

export async function POST(request: Request) {
  clearTokens(await cookies());
  // 303 "See Other": after a POST, the browser follows with a GET to /login.
  return NextResponse.redirect(new URL("/login", request.url), 303);
}
