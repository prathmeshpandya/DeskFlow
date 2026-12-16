// /tickets/new: open a ticket. (The folder name "new" wins over [number], so this isn't ticket #new.)
import type { Metadata } from "next";
import Link from "next/link";

import { NewTicketForm } from "../forms";

export const metadata: Metadata = { title: "New ticket · DeskFlow" };

export default function NewTicketPage() {
  return (
    <>
      <Link href="/tickets" className="mb-4 inline-block text-sm text-indigo-600 hover:underline">← Back to the board</Link>
      <h1 className="mb-4 text-xl font-semibold">New ticket</h1>
      <NewTicketForm />
    </>
  );
}
