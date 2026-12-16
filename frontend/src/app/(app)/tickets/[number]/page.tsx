// /tickets/<number>: one ticket with its conversation and the controls this user is allowed.
// "[number]" in the folder name is a dynamic segment: /tickets/3 gives params.number === "3".
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import {
  getCurrentUser, getTicket, isStaff, listAssignees, listComments,
  type Comment, type Ticket,
} from "@/api/server";
import { PriorityLabel, SLABadge, StatusBadge } from "@/components/badges";
import { formatDate } from "@/lib/ticket-meta";

import { ReplyForm, RequesterTicketForm, StaffTicketForm } from "../forms";

export const metadata: Metadata = { title: "Ticket · DeskFlow" };

export default function TicketPage({ params }: PageProps<"/tickets/[number]">) {
  return (
    <>
      <Link href="/tickets" className="mb-4 inline-block text-sm text-indigo-600 hover:underline">← Back to the board</Link>
      <Suspense fallback={<p className="text-sm text-gray-500">Loading ticket…</p>}>
        <TicketDetail params={params} />
      </Suspense>
    </>
  );
}

async function TicketDetail({ params }: { params: PageProps<"/tickets/[number]">["params"] }) {
  const number = Number((await params).number);
  if (!Number.isInteger(number) || number < 1) notFound();

  // Ask Django for the ticket, its comments and the user at the same time, not one after another.
  const [ticket, comments, me] = await Promise.all([getTicket(number), listComments(number), getCurrentUser()]);
  // Not found, or another company's / another requester's ticket: Django says 404 for both.
  if (!ticket) notFound();

  const staff = isStaff(me);
  const assignees = staff ? await listAssignees() : [];

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_18rem]">
      <article className="min-w-0">
        <div className="mb-2 flex items-center gap-3 text-sm">
          <span className="text-gray-500">#{ticket.number}</span>
          <StatusBadge status={ticket.status ?? "open"} />
          <PriorityLabel priority={ticket.priority ?? "medium"} />
        </div>
        <h1 className="mb-1 text-2xl font-semibold">{ticket.title}</h1>
        <p className="mb-4 text-sm text-gray-500">
          Opened by {ticket.requester.username} on {formatDate(ticket.created_at)}
        </p>
        <p className="mb-8 whitespace-pre-wrap text-sm leading-relaxed">
          {ticket.description || <span className="text-gray-400">No description.</span>}
        </p>

        <h2 className="mb-3 text-sm font-semibold uppercase text-gray-500">Conversation</h2>
        <ol className="mb-6 flex flex-col gap-3">
          {comments.length === 0 && <li className="text-sm text-gray-500">No replies yet.</li>}
          {comments.map((comment) => <CommentItem key={comment.id} comment={comment} />)}
        </ol>
        <ReplyForm number={ticket.number} canWriteInternal={staff} />
      </article>

      <aside className="flex flex-col gap-6">
        <SLAPanel ticket={ticket} />
        <section>
          <h2 className="mb-3 text-sm font-semibold uppercase text-gray-500">{staff ? "Manage" : "Edit your ticket"}</h2>
          {staff ? <StaffTicketForm ticket={ticket} assignees={assignees} /> : <RequesterTicketForm ticket={ticket} />}
        </section>
      </aside>
    </div>
  );
}

function CommentItem({ comment }: { comment: Comment }) {
  return (
    <li className={`rounded-md border p-3 text-sm ${comment.is_internal ? "border-amber-200 bg-amber-50" : "border-gray-200 bg-white"}`}>
      <div className="mb-1 flex items-center gap-2 text-xs text-gray-500">
        <span className="font-medium text-gray-800">{comment.author.username}</span>
        <span>{formatDate(comment.created_at)}</span>
        {comment.is_internal && <span className="font-semibold text-amber-700">Internal note</span>}
      </div>
      <p className="whitespace-pre-wrap">{comment.body}</p>
    </li>
  );
}

function SLAPanel({ ticket }: { ticket: Ticket }) {
  const rows = [
    { name: "First response", state: ticket.first_response_sla, due: ticket.first_response_due, done: ticket.first_responded_at },
    { name: "Resolution", state: ticket.resolution_sla, due: ticket.resolution_due, done: ticket.resolved_at },
  ];
  return (
    <section className="rounded-lg border border-gray-200 p-4">
      <h2 className="mb-3 text-sm font-semibold uppercase text-gray-500">SLA</h2>
      <dl className="flex flex-col gap-3 text-sm">
        {rows.map((row) => (
          <div key={row.name}>
            <dt className="mb-1 flex items-center justify-between">
              <span className="font-medium">{row.name}</span>
              <SLABadge state={row.state} />
            </dt>
            <dd className="text-xs text-gray-500">
              Due {formatDate(row.due)}{row.done ? ` · done ${formatDate(row.done)}` : ""}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
