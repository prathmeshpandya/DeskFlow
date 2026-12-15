// The typed DeskFlow API client for Server Components.
// Every call is checked against schema.d.ts (generated from Django with `npm run gen:api`):
// a wrong URL, a missing parameter or a misspelled field is a TypeScript error.
import "server-only";

import { io } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { createApiClient } from "@/api/client";
import type { components } from "@/api/schema";
import { ACCESS_COOKIE } from "@/lib/auth";

// Short names for the types used across the app.
export type Ticket = components["schemas"]["Ticket"];
export type Me = components["schemas"]["Me"];
export type TicketStatus = components["schemas"]["StatusEnum"];
export type TicketPriority = components["schemas"]["PriorityEnum"];
export type SLAState = components["schemas"]["SLAStateEnum"];

/** A client that sends the logged-in user's access token with every request. */
export async function getApi() {
  const token = (await cookies()).get(ACCESS_COOKIE)?.value;
  // io() tells Next.js that a network call to Django follows. Without it, Next.js may try to
  // prerender past this point (cookies can be known early during prefetching) and then trips
  // over the fetch helpers reading the current time. With it, this part always runs per request.
  await io();
  return createApiClient(token);
}

/** The logged-in user. React's cache() runs it at most once per request, however many
 *  components ask. If the token isn't accepted, the user goes back to the login page. */
export const getCurrentUser = cache(async (): Promise<Me> => {
  const api = await getApi();
  const { data } = await api.GET("/api/me/");
  if (!data) redirect("/login");
  return data;
});
