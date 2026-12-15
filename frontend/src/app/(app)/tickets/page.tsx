// /tickets: the logged-in user's tickets. Django decides which ones (Day 2's visible_to), so a
// requester sees their own and an agent sees the whole company's. The full board comes on Day 5.
import type { Metadata } from "next";
import { Suspense } from "react";

import { getApi, type Ticket } from "@/api/server";
import { PriorityLabel, SLABadge, StatusBadge } from "@/components/badges";

export const metadata: Metadata = { title: "Tickets · DeskFlow" };

export default function TicketsPage() {
  return (
    <>
      <h1 className="mb-4 text-xl font-semibold">Tickets</h1>
      <Suspense fallback={<p className="text-sm text-gray-500">Loading tickets…</p>}>
        <TicketTable />
      </Suspense>
    </>
  );
}

async function TicketTable() {
  const api = await getApi();
  const { data, error } = await api.GET("/api/tickets/");
  if (error || !data) {
    return <p className="text-sm text-red-600">Couldn&apos;t load tickets. Is the Django server running?</p>;
  }
  if (data.results.length === 0) {
    return <p className="text-sm text-gray-500">No tickets yet.</p>;
  }

  return (
    <table className="w-full text-left text-sm">
      <thead className="border-b border-gray-200 text-xs uppercase text-gray-500">
        <tr>
          <th className="py-2 pr-4">#</th>
          <th className="py-2 pr-4">Title</th>
          <th className="py-2 pr-4">Status</th>
          <th className="py-2 pr-4">Priority</th>
          <th className="py-2 pr-4">Assignee</th>
          <th className="py-2 pr-4">First response</th>
          <th className="py-2">Resolution</th>
        </tr>
      </thead>
      <tbody>
        {data.results.map((ticket) => <TicketRow key={ticket.number} ticket={ticket} />)}
      </tbody>
    </table>
  );
}

function TicketRow({ ticket }: { ticket: Ticket }) {
  return (
    <tr className="border-b border-gray-100">
      <td className="py-2 pr-4 text-gray-500">{ticket.number}</td>
      <td className="py-2 pr-4 font-medium">{ticket.title}</td>
      <td className="py-2 pr-4"><StatusBadge status={ticket.status ?? "open"} /></td>
      <td className="py-2 pr-4"><PriorityLabel priority={ticket.priority ?? "medium"} /></td>
      <td className="py-2 pr-4">{ticket.assignee?.username ?? <span className="text-gray-400">Unassigned</span>}</td>
      <td className="py-2 pr-4"><SLABadge state={ticket.first_response_sla} title={due(ticket.first_response_due)} /></td>
      <td className="py-2"><SLABadge state={ticket.resolution_sla} title={due(ticket.resolution_due)} /></td>
    </tr>
  );
}

function due(iso: string | null | undefined) {
  return iso ? `Due ${new Date(iso).toLocaleString("en-GB", { timeZone: "UTC" })} UTC` : "No deadline";
}
