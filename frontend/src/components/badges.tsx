// Small coloured labels for ticket status, priority and SLA state.
import {
  PRIORITY_LABEL, SLA_LABEL, STATUS_LABEL,
  type SLAState, type TicketPriority, type TicketStatus,
} from "@/lib/ticket-meta";

const STATUS_STYLE: Record<TicketStatus, string> = {
  open: "bg-blue-50 text-blue-700",
  in_progress: "bg-amber-50 text-amber-700",
  waiting: "bg-purple-50 text-purple-700",
  resolved: "bg-green-50 text-green-700",
  closed: "bg-gray-100 text-gray-600",
};

const PRIORITY_STYLE: Record<TicketPriority, string> = {
  low: "text-gray-500",
  medium: "text-gray-700",
  high: "text-orange-600 font-medium",
  urgent: "text-red-600 font-semibold",
};

const SLA_STYLE: Record<SLAState, string> = {
  no_sla: "bg-gray-100 text-gray-500",
  on_track: "bg-blue-50 text-blue-700",
  met: "bg-green-50 text-green-700",
  breached: "bg-red-50 text-red-700",
};

const pill = "inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium";

export function StatusBadge({ status }: { status: TicketStatus }) {
  return <span className={`${pill} ${STATUS_STYLE[status]}`}>{STATUS_LABEL[status]}</span>;
}

export function PriorityLabel({ priority }: { priority: TicketPriority }) {
  return <span className={`text-xs ${PRIORITY_STYLE[priority]}`}>{PRIORITY_LABEL[priority]}</span>;
}

export function SLABadge({ state, title }: { state: SLAState; title?: string }) {
  return <span title={title} className={`${pill} ${SLA_STYLE[state]}`}>{SLA_LABEL[state]}</span>;
}
