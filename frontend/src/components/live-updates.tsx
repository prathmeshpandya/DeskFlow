"use client";
// Keeps the open page up to date when someone else changes a ticket ("smart polling").
//
// Every 10 seconds, while the tab is visible, it asks /live/version for a fingerprint of the
// user's tickets and comments. Only when the fingerprint differs from last time does it call
// router.refresh(), which re-renders the page's server components with fresh data from Django,
// without a full page reload and without losing what the user is typing in client components.

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

const CHECK_EVERY_MS = 10_000;

export function LiveUpdates() {
  const router = useRouter();
  const lastVersion = useRef<string | null>(null);
  const [connected, setConnected] = useState(true);

  useEffect(() => {
    async function check() {
      if (document.visibilityState !== "visible") return; // a hidden tab doesn't need updates
      try {
        const response = await fetch("/live/version", { cache: "no-store" });
        // redirected: the login expired and proxy.ts sent us to /login instead.
        if (!response.ok || response.redirected) throw new Error("not available");
        const { version } = (await response.json()) as { version: string };
        setConnected(true);
        if (lastVersion.current !== null && version !== lastVersion.current) router.refresh();
        lastVersion.current = version;
      } catch {
        setConnected(false); // try again on the next tick
      }
    }

    check();
    const timer = setInterval(check, CHECK_EVERY_MS);
    // Coming back to the tab: check at once instead of waiting for the next tick.
    const onVisibilityChange = () => document.visibilityState === "visible" && check();
    document.addEventListener("visibilitychange", onVisibilityChange);
    // Cleanup when the component goes away: stop the timer and the listener.
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [router]);

  return (
    <span
      className="flex items-center gap-1.5 text-xs text-gray-500"
      title={connected ? "This page updates automatically" : "Live updates paused: can't reach the server"}
    >
      <span className={`h-2 w-2 rounded-full ${connected ? "bg-green-500" : "bg-gray-300"}`} aria-hidden />
      {connected ? "Live" : "Offline"}
    </span>
  );
}
