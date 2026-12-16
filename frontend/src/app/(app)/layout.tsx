// The app shell for every logged-in page. "(app)" in the folder name is a route group: it
// shares this layout without adding "/app" to the URL, so the tickets page is just /tickets.
import Link from "next/link";
import { Suspense } from "react";

import { getCurrentUser } from "@/api/server";
import { LiveUpdates } from "@/components/live-updates";

export default function AppLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex min-h-screen flex-1 flex-col">
      <header className="flex items-center justify-between border-b border-gray-200 bg-white px-6 py-3">
        <Link href="/tickets" className="text-lg font-semibold">DeskFlow</Link>
        <div className="flex items-center gap-4">
          <LiveUpdates />
          {/* Reading the user needs the request's cookies, so it streams in behind Suspense
              while the rest of the shell shows immediately. */}
          <Suspense fallback={<span className="text-sm text-gray-400">Loading…</span>}>
            <CurrentUser />
          </Suspense>
          <form action="/auth/logout" method="post">
            <button className="rounded-md border border-gray-300 px-3 py-1 text-sm hover:bg-gray-50">Log out</button>
          </form>
        </div>
      </header>
      <div className="flex flex-1">
        <nav className="w-48 border-r border-gray-200 bg-gray-50 p-4">
          <ul className="space-y-1 text-sm">
            <li><Link href="/tickets" className="block rounded-md px-3 py-2 font-medium hover:bg-gray-200">Tickets</Link></li>
            <li><Link href="/tickets/new" className="block rounded-md px-3 py-2 font-medium hover:bg-gray-200">New ticket</Link></li>
          </ul>
        </nav>
        {/* min-w-0: lets wide content (the board) scroll inside main instead of stretching the page */}
        <main className="min-w-0 flex-1 bg-white p-6">{children}</main>
      </div>
    </div>
  );
}

async function CurrentUser() {
  const me = await getCurrentUser();
  return (
    <div className="text-right text-sm leading-tight">
      <div className="font-medium">{me.tenant.name}</div>
      <div className="text-gray-500">{me.username} · {me.role}</div>
    </div>
  );
}
