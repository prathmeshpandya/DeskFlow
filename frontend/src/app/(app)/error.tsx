"use client";
// Shown instead of a page when something unexpected goes wrong while rendering it or running a
// form's Server Action (for example, Django is down). The app shell around it keeps working.
// Error boundaries must be Client Components, hence "use client".

export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="max-w-md rounded-lg border border-red-200 bg-red-50 p-4 text-sm">
      <h1 className="mb-1 font-semibold text-red-800">Something went wrong</h1>
      <p className="mb-3 text-red-700">
        DeskFlow couldn&apos;t load this page. If it keeps happening, check that the API server is running.
      </p>
      {/* digest: an id that also appears in the server log, to find the real error there. */}
      {error.digest && <p className="mb-3 font-mono text-xs text-red-600">Reference: {error.digest}</p>}
      <button onClick={reset} className="rounded-md border border-red-300 bg-white px-3 py-1 hover:bg-red-100">
        Try again
      </button>
    </div>
  );
}
