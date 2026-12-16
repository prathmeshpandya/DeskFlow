// GET /live/version -> {"version": "..."}: a short fingerprint of everything the logged-in user
// can see. The browser asks every few seconds (see components/live-updates.tsx) and reloads the
// page's data only when the fingerprint changes. It goes through Next.js (not straight to Django)
// so the token stays in its httpOnly cookie; proxy.ts refreshes the token here too.
import { NextResponse } from "next/server";

import { getApi } from "@/api/server";

export async function GET() {
  const api = await getApi();
  const { data, response } = await api.GET("/api/tickets/changes/");
  if (!data) {
    return NextResponse.json({ error: "unavailable" }, { status: response.status === 401 ? 401 : 502 });
  }
  // no-store: never let a browser or proxy reuse an old answer.
  return NextResponse.json({ version: data.version }, { headers: { "Cache-Control": "no-store" } });
}
