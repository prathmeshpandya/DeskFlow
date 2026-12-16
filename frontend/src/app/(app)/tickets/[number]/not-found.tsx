// Shown when the ticket page calls notFound(): the ticket doesn't exist, or this user may not
// see it. Django answers 404 in both cases, so this page doesn't reveal which one it was.
import Link from "next/link";

export default function TicketNotFound() {
  return (
    <div className="max-w-md">
      <h1 className="mb-2 text-xl font-semibold">Ticket not found</h1>
      <p className="mb-4 text-sm text-gray-600">This ticket doesn&apos;t exist, or you don&apos;t have access to it.</p>
      <Link href="/tickets" className="text-sm text-indigo-600 hover:underline">← Back to the board</Link>
    </div>
  );
}
