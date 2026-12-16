"use server";
// Server Actions: functions that forms and buttons in the browser call directly, but that run on
// the Next.js server. Each one reads the token from the httpOnly cookie (inside getApi), asks
// Django to make the change, and refreshes the ticket pages so they show the new data.
//
// They can be called by anyone who sends a POST request, not only through our buttons, so they
// never trust the browser: Django checks the login, the company and the role on every call.

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { describeError, getApi } from "@/api/server";
import { PRIORITIES, STATUSES, type TicketPriority, type TicketStatus } from "@/lib/ticket-meta";

/** What a form gets back: nothing (yet), an error to show, or a success message. */
export type FormState = { error?: string; ok?: string } | undefined;

function ticketNumber(value: unknown): number {
  const number = Number(value);
  if (!Number.isInteger(number) || number < 1) throw new Error("Invalid ticket number.");
  return number;
}

function text(formData: FormData, name: string): string | undefined {
  const value = formData.get(name);
  return typeof value === "string" ? value.trim() : undefined;
}

function afterChange() {
  // Re-render the board and every ticket page with fresh data from Django, and drop any copy
  // the browser prefetched.
  revalidatePath("/tickets", "layout");
}

/** Board drag-and-drop: move a ticket to another status column. */
export async function moveTicket(number: number, status: TicketStatus): Promise<FormState> {
  if (!STATUSES.includes(status)) return { error: "Unknown status." };
  const api = await getApi();
  const { error, response } = await api.PATCH("/api/tickets/{number}/", {
    params: { path: { number: ticketNumber(number) } },
    body: { status },
  });
  if (response.status === 401) redirect("/login");
  if (error) return { error: describeError(error, "Couldn't move the ticket.") };
  afterChange();
  return { ok: "Moved." };
}

/** The detail page's side panel. Only the fields present in the form are sent, so a requester's
 *  form (title, description) and an agent's form (status, priority, assignee) share this action. */
export async function updateTicket(_previous: FormState, formData: FormData): Promise<FormState> {
  const number = ticketNumber(formData.get("number"));
  const body: {
    title?: string; description?: string; status?: TicketStatus; priority?: TicketPriority; assignee_id?: number | null;
  } = {};

  const title = text(formData, "title");
  if (title !== undefined) body.title = title;
  const description = text(formData, "description");
  if (description !== undefined) body.description = description;
  const status = text(formData, "status");
  if (status !== undefined) body.status = status as TicketStatus;
  const priority = text(formData, "priority");
  if (priority !== undefined) body.priority = priority as TicketPriority;
  const assignee = text(formData, "assignee_id");
  if (assignee !== undefined) body.assignee_id = assignee === "" ? null : Number(assignee);

  const api = await getApi();
  const { error, response } = await api.PATCH("/api/tickets/{number}/", { params: { path: { number } }, body });
  if (response.status === 401) redirect("/login");
  if (error) return { error: describeError(error, "Couldn't save the ticket.") };
  afterChange();
  return { ok: "Saved." };
}

export async function addComment(_previous: FormState, formData: FormData): Promise<FormState> {
  const number = ticketNumber(formData.get("number"));
  const body = text(formData, "body");
  if (!body) return { error: "Write a message first." };

  const api = await getApi();
  const { error, response } = await api.POST("/api/tickets/{number}/comments/", {
    params: { path: { number } },
    body: { body, is_internal: formData.get("is_internal") === "on" }, // a checked checkbox sends "on"
  });
  if (response.status === 401) redirect("/login");
  if (error) return { error: describeError(error, "Couldn't post the reply.") };
  afterChange();
  return { ok: "Posted." };
}

export async function createTicket(_previous: FormState, formData: FormData): Promise<FormState> {
  const title = text(formData, "title");
  if (!title) return { error: "Give the ticket a title." };
  const priority = text(formData, "priority") as TicketPriority | undefined;

  const api = await getApi();
  const { data, error, response } = await api.POST("/api/tickets/", {
    body: {
      title,
      description: text(formData, "description") ?? "",
      ...(priority && PRIORITIES.includes(priority) ? { priority } : {}),
    },
  });
  if (response.status === 401) redirect("/login");
  if (error || !data) return { error: describeError(error, "Couldn't create the ticket.") };
  afterChange();
  redirect(`/tickets/${data.number}`); // go straight to the new ticket
}
