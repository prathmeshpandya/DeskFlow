"use client";
// The forms on the ticket pages. Each one calls a Server Action through React's useActionState,
// which gives back: the action's last result (error or success message), a version of the action
// to put on <form action={...}>, and `pending` while the request is running.

import { useActionState, useRef } from "react";

import type { Ticket, UserSummary } from "@/api/server";
import { PRIORITIES, PRIORITY_LABEL, STATUSES, STATUS_LABEL } from "@/lib/ticket-meta";

import { addComment, createTicket, updateTicket, type FormState } from "./actions";

const field = "w-full rounded-md border border-gray-300 px-3 py-2 text-sm";
const label = "flex flex-col gap-1 text-xs font-medium text-gray-600";
const primaryButton =
  "rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60";

function Feedback({ state }: { state: FormState }) {
  if (state?.error) return <p role="alert" className="text-sm text-red-600">{state.error}</p>;
  if (state?.ok) return <p role="status" className="text-sm text-green-700">{state.ok}</p>;
  return null;
}

/** Reply box under the conversation. Staff can tick "internal note" (hidden from the requester). */
export function ReplyForm({ number, canWriteInternal }: { number: number; canWriteInternal: boolean }) {
  const formRef = useRef<HTMLFormElement>(null);
  const [state, action, pending] = useActionState(async (previous: FormState, formData: FormData) => {
    const result = await addComment(previous, formData);
    if (result?.ok) formRef.current?.reset(); // clear the textarea after a successful post
    return result;
  }, undefined);
  return (
    <form ref={formRef} action={action} className="flex flex-col gap-2">
      <input type="hidden" name="number" value={number} />
      <textarea name="body" rows={3} required placeholder="Write a reply…" className={field} />
      <div className="flex items-center justify-between gap-3">
        {canWriteInternal ? (
          <label className="flex items-center gap-2 text-sm text-gray-600">
            <input type="checkbox" name="is_internal" /> Internal note (only IT staff see it)
          </label>
        ) : <span />}
        <button disabled={pending} className={primaryButton}>{pending ? "Posting…" : "Post reply"}</button>
      </div>
      <Feedback state={state} />
    </form>
  );
}

/** Side panel for agents and admins: status, priority and assignee. */
export function StaffTicketForm({ ticket, assignees }: { ticket: Ticket; assignees: UserSummary[] }) {
  const [state, action, pending] = useActionState(updateTicket, undefined);
  return (
    <form action={action} className="flex flex-col gap-3">
      <input type="hidden" name="number" value={ticket.number} />
      {/* key: after a save, React resets the form, and an already-shown <select> ignores a new
          defaultValue. Changing the key whenever the ticket changes rebuilds these fields with the
          fresh values from Django, while the "Saved." message below stays. */}
      <fieldset key={ticket.updated_at} className="flex flex-col gap-3">
      <label className={label}>
        Status
        <select name="status" defaultValue={ticket.status} className={field}>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}
        </select>
      </label>
      <label className={label}>
        Priority
        <select name="priority" defaultValue={ticket.priority} className={field}>
          {PRIORITIES.map((p) => <option key={p} value={p}>{PRIORITY_LABEL[p]}</option>)}
        </select>
      </label>
      <label className={label}>
        Assignee
        <select name="assignee_id" defaultValue={ticket.assignee?.id ?? ""} className={field}>
          <option value="">Unassigned</option>
          {assignees.map((u) => <option key={u.id} value={u.id}>{u.username}</option>)}
        </select>
      </label>
      </fieldset>
      <button disabled={pending} className={primaryButton}>{pending ? "Saving…" : "Save changes"}</button>
      <Feedback state={state} />
    </form>
  );
}

/** For requesters: they may only change the title and description of their own ticket. */
export function RequesterTicketForm({ ticket }: { ticket: Ticket }) {
  const [state, action, pending] = useActionState(updateTicket, undefined);
  return (
    <form action={action} className="flex flex-col gap-3">
      <input type="hidden" name="number" value={ticket.number} />
      <fieldset key={ticket.updated_at} className="flex flex-col gap-3">
      <label className={label}>
        Title
        <input name="title" defaultValue={ticket.title} required maxLength={200} className={field} />
      </label>
      <label className={label}>
        Description
        <textarea name="description" defaultValue={ticket.description ?? ""} rows={4} className={field} />
      </label>
      </fieldset>
      <button disabled={pending} className={primaryButton}>{pending ? "Saving…" : "Save changes"}</button>
      <Feedback state={state} />
    </form>
  );
}

/** /tickets/new. On success the Server Action redirects to the new ticket. */
export function NewTicketForm() {
  const [state, action, pending] = useActionState(createTicket, undefined);
  return (
    <form action={action} className="flex max-w-xl flex-col gap-4">
      <label className={label}>
        Title
        <input name="title" required maxLength={200} placeholder="e.g. VPN disconnects every 10 minutes" className={field} />
      </label>
      <label className={label}>
        Description
        <textarea name="description" rows={6} placeholder="What happened, since when, what you already tried" className={field} />
      </label>
      <label className={label}>
        Priority
        <select name="priority" defaultValue="medium" className={`${field} max-w-48`}>
          {PRIORITIES.map((p) => <option key={p} value={p}>{PRIORITY_LABEL[p]}</option>)}
        </select>
      </label>
      <div>
        <button disabled={pending} className={primaryButton}>{pending ? "Creating…" : "Create ticket"}</button>
      </div>
      <Feedback state={state} />
    </form>
  );
}
