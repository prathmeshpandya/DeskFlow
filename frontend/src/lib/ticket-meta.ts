// Ticket statuses, priorities and their labels. Safe to use in both server and browser code
// (unlike src/api/server.ts, which is server-only). The types come from the API schema, so a
// new status added in Django is a TypeScript error here until it gets a label.
import type { components } from "@/api/schema";

export type TicketStatus = components["schemas"]["StatusEnum"];
export type TicketPriority = components["schemas"]["PriorityEnum"];
export type SLAState = components["schemas"]["SLAStateEnum"];

export const STATUSES: TicketStatus[] = ["open", "in_progress", "waiting", "resolved", "closed"];
export const PRIORITIES: TicketPriority[] = ["low", "medium", "high", "urgent"];

export const STATUS_LABEL: Record<TicketStatus, string> = {
  open: "Open",
  in_progress: "In progress",
  waiting: "Waiting",
  resolved: "Resolved",
  closed: "Closed",
};

export const PRIORITY_LABEL: Record<TicketPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};

export const SLA_LABEL: Record<SLAState, string> = {
  no_sla: "No SLA",
  on_track: "On track",
  met: "Met",
  breached: "Breached",
};

/** Dates from the API are UTC; show them in the visitor's own time zone, e.g. "16 Dec, 14:05". */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
