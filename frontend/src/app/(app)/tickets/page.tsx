// /tickets: the Kanban board. Django decides which tickets appear (Day 2's visible_to): a
// requester sees their own, an agent the whole company's. Filters live in the URL
// (?assignee=me&priority=urgent&search=vpn), so a filtered board can be bookmarked or shared.
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { getCurrentUser, isStaff, listTickets, type TicketFilters } from "@/api/server";
import { PRIORITIES, PRIORITY_LABEL, type TicketPriority } from "@/lib/ticket-meta";

import { KanbanBoard } from "./kanban-board";

export const metadata: Metadata = { title: "Tickets · DeskFlow" };

export default function TicketsPage({ searchParams }: PageProps<"/tickets">) {
  return (
    <>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-xl font-semibold">Tickets</h1>
        <Link href="/tickets/new" className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700">
          New ticket
        </Link>
      </div>
      {/* The filters come from the URL and the tickets from Django: both are only known when a
          request arrives, so this part streams in behind Suspense. */}
      <Suspense fallback={<p className="text-sm text-gray-500">Loading tickets…</p>}>
        <Board searchParams={searchParams} />
      </Suspense>
    </>
  );
}

function first(value: string | string[] | undefined): string {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

async function Board({ searchParams }: { searchParams: PageProps<"/tickets">["searchParams"] }) {
  const params = await searchParams;
  const me = await getCurrentUser();

  const search = first(params.search);
  const priority = first(params.priority);
  const assignee = first(params.assignee);
  const filters: TicketFilters = {};
  if (search) filters.search = search;
  if (PRIORITIES.includes(priority as TicketPriority)) filters.priority = priority as TicketPriority;
  if (["me", "none"].includes(assignee)) filters.assignee = assignee;

  const tickets = await listTickets(filters);
  const staff = isStaff(me);

  return (
    <>
      <FilterBar search={search} priority={priority} assignee={assignee} showAssignee={staff} />
      <div className="overflow-x-auto pb-2">
        <KanbanBoard tickets={tickets} canDrag={staff} />
      </div>
      {!staff && <p className="mt-3 text-xs text-gray-500">Only IT staff can move tickets between columns.</p>}
    </>
  );
}

/** A plain GET form: submitting it just changes the URL's ?query, so it works without JavaScript. */
function FilterBar({ search, priority, assignee, showAssignee }: {
  search: string; priority: string; assignee: string; showAssignee: boolean;
}) {
  const field = "rounded-md border border-gray-300 px-2 py-1.5 text-sm";
  return (
    <form method="get" className="mb-4 flex flex-wrap items-end gap-3" role="search">
      <label className="flex flex-col text-xs font-medium text-gray-600">
        Search
        <input name="search" defaultValue={search} placeholder="Title or description" className={field} />
      </label>
      <label className="flex flex-col text-xs font-medium text-gray-600">
        Priority
        <select name="priority" defaultValue={priority} className={field}>
          <option value="">Any</option>
          {PRIORITIES.map((p) => <option key={p} value={p}>{PRIORITY_LABEL[p]}</option>)}
        </select>
      </label>
      {showAssignee && (
        <label className="flex flex-col text-xs font-medium text-gray-600">
          Assignee
          <select name="assignee" defaultValue={assignee} className={field}>
            <option value="">Anyone</option>
            <option value="me">Me</option>
            <option value="none">Unassigned</option>
          </select>
        </label>
      )}
      <button className="rounded-md border border-gray-300 px-3 py-1.5 text-sm hover:bg-gray-50">Apply</button>
      {(search || priority || assignee) && (
        <Link href="/tickets" className="py-1.5 text-sm text-indigo-600 hover:underline">Clear</Link>
      )}
    </form>
  );
}
