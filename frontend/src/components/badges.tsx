// Small coloured labels for ticket status, priority and SLA state. The types come from the API
// schema, so if Django ever adds a new status, TypeScript points out that a label is missing.
import type { SLAState, TicketPriority, TicketStatus } from "@/api/server";

const STATUS: Record<TicketStatus, { label: string; className: string }> = {
  open: { label: "Open", className: "bg-blue-50 text-blue-700" },
  in_progress: { label: "In progress", className: "bg-amber-50 text-amber-700" },
  waiting: { label: "Waiting", className: "bg-purple-50 text-purple-700" },
  resolved: { label: "Resolved", className: "bg-green-50 text-green-700" },
  closed: { label: "Closed", className: "bg-gray-100 text-gray-600" },
};

const PRIORITY: Record<TicketPriority, { label: string; className: string }> = {
  low: { label: "Low", className: "text-gray-500" },
  medium: { label: "Medium", className: "text-gray-700" },
  high: { label: "High", className: "text-orange-600 font-medium" },
  urgent: { label: "Urgent", className: "text-red-600 font-semibold" },
};

const SLA: Record<SLAState, { label: string; className: string }> = {
  no_sla: { label: "No SLA", className: "bg-gray-100 text-gray-500" },
  on_track: { label: "On track", className: "bg-blue-50 text-blue-700" },
  met: { label: "Met", className: "bg-green-50 text-green-700" },
  breached: { label: "Breached", className: "bg-red-50 text-red-700" },
};

const pill = "inline-block rounded-full px-2 py-0.5 text-xs font-medium";

export function StatusBadge({ status }: { status: TicketStatus }) {
  const { label, className } = STATUS[status];
  return <span className={`${pill} ${className}`}>{label}</span>;
}

export function PriorityLabel({ priority }: { priority: TicketPriority }) {
  const { label, className } = PRIORITY[priority];
  return <span className={`text-sm ${className}`}>{label}</span>;
}

export function SLABadge({ state, title }: { state: SLAState; title: string }) {
  const { label, className } = SLA[state];
  return <span title={title} className={`${pill} ${className}`}>{label}</span>;
}
