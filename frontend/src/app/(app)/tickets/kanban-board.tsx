"use client";
// The Kanban board: one column per status, one card per ticket. Agents and admins drag cards
// between columns to change a ticket's status; requesters see the same board read-only.
//
// Moves are "optimistic": the card jumps to its new column at once, while the Server Action asks
// Django in the background. If Django refuses, the card goes back and a message explains why.

import {
  DndContext, KeyboardSensor, PointerSensor, useDraggable, useDroppable, useSensor, useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import Link from "next/link";
import { useOptimistic, useRef, useState, useTransition, type RefObject } from "react";

import type { Ticket } from "@/api/server";
import { PriorityLabel, SLABadge } from "@/components/badges";
import { STATUSES, STATUS_LABEL, type TicketStatus } from "@/lib/ticket-meta";

import { moveTicket } from "./actions";

type Move = { number: number; status: TicketStatus };

export function KanbanBoard({ tickets, canDrag }: { tickets: Ticket[]; canDrag: boolean }) {
  // useOptimistic shows a temporary version of `tickets` while a move is in progress. When the
  // move ends, React switches back to the real `tickets` from the server: updated if Django
  // accepted the move, unchanged (so the card jumps back) if it refused.
  const [shown, applyMove] = useOptimistic(tickets, (current: Ticket[], move: Move) =>
    current.map((t) => (t.number === move.number ? { ...t, status: move.status } : t)),
  );
  const [error, setError] = useState<string | null>(null);
  const [, startTransition] = useTransition();
  const justDragged = useRef(false);

  const sensors = useSensors(
    // A drag only starts after the pointer moves 6px, so a normal click still opens the ticket.
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    // Keyboard dragging: focus a card, Space to pick it up, arrow keys, Space to drop, Escape to
    // cancel. Enter is left out on purpose, so Enter still opens the ticket like any link.
    useSensor(KeyboardSensor, {
      keyboardCodes: { start: ["Space"], end: ["Space"], cancel: ["Escape"] },
    }),
  );

  function handleDragEnd({ active, over }: DragEndEvent) {
    // The pointer is released over the card itself, which would count as a click and open the
    // ticket. Ignore clicks for a moment after a drag.
    justDragged.current = true;
    setTimeout(() => (justDragged.current = false), 0);

    if (!over) return;
    const number = Number(active.id);
    const status = over.id as TicketStatus;
    if (shown.find((t) => t.number === number)?.status === status) return;

    setError(null);
    startTransition(async () => {
      applyMove({ number, status });
      try {
        const result = await moveTicket(number, status);
        if (result?.error) setError(`Ticket #${number} wasn't moved: ${result.error}`);
      } catch {
        // The action itself failed, e.g. the server couldn't reach Django.
        setError(`Ticket #${number} wasn't moved: the server didn't answer. Try again.`);
      }
    });
  }

  return (
    <>
      {error && (
        <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>
      )}
      {/* id: a fixed id keeps dnd-kit's accessibility attributes identical on server and browser. */}
      <DndContext id="ticket-board" sensors={sensors} onDragEnd={handleDragEnd}>
        <div className="grid min-w-[900px] grid-cols-5 gap-3">
          {STATUSES.map((status) => (
            <Column
              key={status}
              status={status}
              tickets={shown.filter((t) => t.status === status)}
              canDrag={canDrag}
              justDragged={justDragged}
            />
          ))}
        </div>
      </DndContext>
    </>
  );
}

function Column({ status, tickets, canDrag, justDragged }: {
  status: TicketStatus; tickets: Ticket[]; canDrag: boolean; justDragged: RefObject<boolean>;
}) {
  const { setNodeRef, isOver } = useDroppable({ id: status }); // a column is a drop target
  return (
    <section
      ref={setNodeRef}
      aria-label={STATUS_LABEL[status]}
      className={`flex min-h-64 flex-col gap-2 rounded-lg p-2 ${isOver ? "bg-indigo-50 ring-2 ring-indigo-200" : "bg-gray-50"}`}
    >
      <h2 className="flex items-center justify-between px-1 text-xs font-semibold uppercase text-gray-500">
        {STATUS_LABEL[status]}
        <span className="rounded-full bg-gray-200 px-2 text-gray-600">{tickets.length}</span>
      </h2>
      {tickets.map((ticket) => (
        <Card key={ticket.number} ticket={ticket} canDrag={canDrag} justDragged={justDragged} />
      ))}
    </section>
  );
}

function Card({ ticket, canDrag, justDragged }: { ticket: Ticket; canDrag: boolean; justDragged: RefObject<boolean> }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: String(ticket.number),
    disabled: !canDrag,
    // dnd-kit would label the card a "button"; it's a link that can also be dragged.
    attributes: { role: "link" },
  });
  const style = transform ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` } : undefined;

  return (
    <Link
      href={`/tickets/${ticket.number}`}
      ref={setNodeRef}
      style={style}
      // Drag behaviour and its screen-reader hints only for staff. For requesters the card is a
      // plain link (otherwise it would be announced as a disabled control).
      {...(canDrag ? { ...listeners, ...attributes } : {})}
      onClickCapture={(event) => {
        if (justDragged.current) event.preventDefault();
      }}
      className={`block rounded-md border border-gray-200 bg-white p-3 text-sm shadow-sm hover:border-indigo-300 ${
        isDragging ? "z-10 opacity-80 shadow-lg" : ""
      } ${canDrag ? "cursor-grab active:cursor-grabbing" : ""}`}
    >
      <div className="mb-1 flex items-center justify-between text-xs text-gray-500">
        <span>#{ticket.number}</span>
        <PriorityLabel priority={ticket.priority ?? "medium"} />
      </div>
      <p className="mb-2 font-medium leading-snug">{ticket.title}</p>
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="truncate text-gray-500">{ticket.assignee?.username ?? "Unassigned"}</span>
        <SLABadge state={ticket.resolution_sla} title="Resolution SLA" />
      </div>
    </Link>
  );
}
