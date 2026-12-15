// One place that creates typed DeskFlow API clients (used by lib/auth.ts and api/server.ts).
import "server-only";

import createClient from "openapi-fetch";

import type { paths } from "@/api/schema";

// Where Django runs. Set DJANGO_API_URL in frontend/.env.local to change it.
export const DJANGO_API_URL = process.env.DJANGO_API_URL ?? "http://127.0.0.1:8000";

/**
 * openapi-fetch hands fetch() a Request object, and Node then sends its body in chunks
 * ("Transfer-Encoding: chunked") without a Content-Length. Django's development server doesn't
 * support chunked request bodies and answers 400. Reading the body into a string first makes
 * fetch send a normal Content-Length instead.
 */
async function fetchWithContentLength(request: Request): Promise<Response> {
  const hasBody = request.method !== "GET" && request.method !== "HEAD";
  return fetch(request.url, {
    method: request.method,
    headers: request.headers,
    body: hasBody ? await request.text() : undefined,
    signal: request.signal,
    cache: "no-store", // always ask Django; never reuse an old answer
  });
}

export function createApiClient(accessToken?: string) {
  return createClient<paths>({
    baseUrl: DJANGO_API_URL,
    fetch: fetchWithContentLength,
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
}
