// The typed DeskFlow API client for Server Components and Server Actions.
// Every call is checked against schema.d.ts (generated from Django with `npm run gen:api`):
// a wrong URL, a missing parameter or a misspelled field is a TypeScript error.
import "server-only";

import { io } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { cache } from "react";

import { createApiClient } from "@/api/client";
import type { components, paths } from "@/api/schema";
import { ACCESS_COOKIE } from "@/lib/auth";

// Short names for the types used across the app.
type Schemas = components["schemas"];
export type Ticket = Schemas["Ticket"];
export type Comment = Schemas["Comment"];
export type UserSummary = Schemas["UserSummary"];
export type Me = Schemas["Me"];
export type TicketFilters = NonNullable<paths["/api/tickets/"]["get"]["parameters"]["query"]>;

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

export const isStaff = (me: Me) => me.role === "agent" || me.role === "admin";

// Django sends 25 items per page. These read every page, which is fine for a company's open
// tickets; a very large desk would need server-side paging on the board instead.
const MAX_PAGES = 20;

export async function listTickets(filters: TicketFilters): Promise<Ticket[]> {
  const api = await getApi();
  const tickets: Ticket[] = [];
  for (let page = 1; page <= MAX_PAGES; page++) {
    const { data, response } = await api.GET("/api/tickets/", { params: { query: { ...filters, page } } });
    if (response.status === 401) redirect("/login");
    if (!data) throw new Error(`Couldn't load tickets (HTTP ${response.status}).`);
    tickets.push(...data.results);
    if (!data.next) break;
  }
  return tickets;
}

/** One ticket, or null if it doesn't exist or this user may not see it (Django answers 404
 *  for both, on purpose). */
export async function getTicket(number: number): Promise<Ticket | null> {
  const api = await getApi();
  const { data, response } = await api.GET("/api/tickets/{number}/", { params: { path: { number } } });
  if (response.status === 401) redirect("/login");
  return data ?? null;
}

export async function listComments(number: number): Promise<Comment[]> {
  const api = await getApi();
  const comments: Comment[] = [];
  for (let page = 1; page <= MAX_PAGES; page++) {
    const { data } = await api.GET("/api/tickets/{number}/comments/", {
      params: { path: { number }, query: { page } },
    });
    if (!data) break;
    comments.push(...data.results);
    if (!data.next) break;
  }
  return comments;
}

/** Colleagues who can be assigned tickets (agents and admins of the same company). */
export async function listAssignees(): Promise<UserSummary[]> {
  const api = await getApi();
  const { data } = await api.GET("/api/users/", {});
  return (data?.results ?? []).filter((user) => user.role === "agent" || user.role === "admin");
}

/** Turn a Django REST Framework error body into one readable sentence.
 *  403/404 bodies look like {"detail": "..."}; 400 bodies like {"field": ["message", ...]}. */
export function describeError(error: unknown, fallback = "Something went wrong."): string {
  if (!error || typeof error !== "object") return fallback;
  const body = error as Record<string, unknown>;
  if (typeof body.detail === "string") return body.detail;
  const messages = Object.entries(body).map(([field, value]) => {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    return field === "non_field_errors" ? text : `${field.replace(/_id$/, "")}: ${text}`;
  });
  return messages.join(" ") || fallback;
}
