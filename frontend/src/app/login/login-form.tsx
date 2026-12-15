"use client";
// "use client": this component runs in the browser, because it reacts to typing and clicks.

import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { safeNext } from "@/lib/safe-next";

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  // ?error=1 is set by /auth/login when a plain (no-JavaScript) form post failed.
  const [error, setError] = useState<string | null>(params.get("error") ? "Wrong username or password." : null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); // JavaScript is running: send it with fetch and stay on the page
    setPending(true);
    setError(null);
    const form = new FormData(event.currentTarget);
    const response = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: form.get("username"), password: form.get("password") }),
    });
    if (response.ok) {
      router.replace(next); // replace: the Back button shouldn't return to the login form
      router.refresh();
    } else {
      const body = (await response.json().catch(() => ({}))) as { error?: string };
      setError(body.error ?? "Login failed. Try again.");
      setPending(false);
    }
  }

  return (
    // method="post" + action: if JavaScript never loads, the browser still POSTs the form to
    // /auth/login. Without them it would default to GET and put the password in the URL.
    <form onSubmit={handleSubmit} method="post" action="/auth/login" className="flex flex-col gap-4">
      <input type="hidden" name="next" value={next} />
      <label className="flex flex-col gap-1 text-sm font-medium">
        Username
        <input name="username" required autoComplete="username" autoFocus
               className="rounded-md border border-gray-300 px-3 py-2 font-normal" />
      </label>
      <label className="flex flex-col gap-1 text-sm font-medium">
        Password
        <input name="password" type="password" required autoComplete="current-password"
               className="rounded-md border border-gray-300 px-3 py-2 font-normal" />
      </label>
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
      <button type="submit" disabled={pending}
              className="rounded-md bg-indigo-600 px-3 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-60">
        {pending ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
