// Turning API error bodies into text for people. Plain code with no server-only imports, so it
// can be unit-tested on its own.

/** Turn a Django REST Framework error body into one readable sentence.
 *  403/404 bodies look like {"detail": "..."}; 400 bodies like {"field": ["message", ...]}. */
export function describeError(error: unknown, fallback = "Something went wrong."): string {
  if (!error || typeof error !== "object") return fallback;
  const body = error as Record<string, unknown>;
  if (typeof body.detail === "string") return body.detail;
  const messages = Object.entries(body).map(([field, value]) => {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    return field === "non_field_errors" ? text : `${field.replace(/_id$/, "")}: ${text}`;
  });
  return messages.join(" ") || fallback;
}
