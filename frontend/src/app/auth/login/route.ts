// POST /auth/login
// A route handler is server code at a URL. This one asks Django for tokens and stores them in
// httpOnly cookies, so the tokens never reach page JavaScript.
//
// It accepts two kinds of request:
//   - JSON from the login form's JavaScript   -> answers with JSON ({ok} or {error})
//   - a plain HTML form post (JavaScript off)  -> answers with a redirect
// The second one is a fallback, so the form still works, and never puts the password in the
// URL, if the page's JavaScript fails to load.
import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { obtainTokens, saveTokens } from "@/lib/auth";
import { safeNext } from "@/lib/safe-next";

const WRONG_LOGIN = "Wrong username or password.";

export async function POST(request: Request) {
  const isJson = request.headers.get("content-type")?.includes("application/json") ?? false;
  const fields = isJson
    ? ((await request.json().catch(() => ({}))) as Record<string, unknown>)
    : Object.fromEntries(await request.formData());
  const { username, password } = fields;
  const next = safeNext(fields.next);

  const tokens =
    typeof username === "string" && typeof password === "string" && username && password
      ? await obtainTokens(username, password)
      : null;

  if (!tokens) {
    // Same message for a wrong username or a wrong password, so nobody can probe which
    // usernames exist.
    if (isJson) return NextResponse.json({ error: WRONG_LOGIN }, { status: 401 });
    const back = new URL("/login", request.url);
    back.searchParams.set("error", "1");
    back.searchParams.set("next", next);
    return NextResponse.redirect(back, 303);
  }

  saveTokens(await cookies(), tokens);
  return isJson ? NextResponse.json({ ok: true }) : NextResponse.redirect(new URL(next, request.url), 303);
}
