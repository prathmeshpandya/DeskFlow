// Unit tests for the small functions that guard logins and show errors.
import { describe, expect, it } from "vitest";

import { needsRefresh, tokenExpiry } from "@/lib/auth";
import { describeError } from "@/lib/errors";
import { safeNext } from "@/lib/safe-next";

describe("safeNext (where to go after logging in)", () => {
  it.each(["/tickets", "/tickets/3", "/tickets?priority=urgent"])("allows a path inside the site: %s", (path) => {
    expect(safeNext(path)).toBe(path);
  });

  const unsafe: [unknown, string][] = [
    ["//evil.example", "a protocol-relative URL to another site"],
    ["https://evil.example", "a full URL to another site"],
    ["tickets", "a path without a leading slash"],
    ["", "an empty value"],
    [null, "no value"],
    [42, "something that isn't text"],
  ];
  it.each(unsafe)("falls back to /tickets for %s (%s)", (value) => {
    expect(safeNext(value)).toBe("/tickets");
  });
});

describe("describeError (Django error bodies -> one sentence)", () => {
  it("uses the detail message of 403/404 errors", () => {
    expect(describeError({ detail: "You can't change: priority." })).toBe("You can't change: priority.");
  });

  it("names the field for validation errors, without the _id suffix", () => {
    expect(describeError({ assignee_id: ["Only agents and admins can be assigned."] }))
      .toBe("assignee: Only agents and admins can be assigned.");
  });

  it("shows general errors without a field name", () => {
    expect(describeError({ non_field_errors: ["Resolution time can't be shorter."] }))
      .toBe("Resolution time can't be shorter.");
  });

  it("falls back when there is nothing useful", () => {
    expect(describeError(undefined, "Couldn't save.")).toBe("Couldn't save.");
    expect(describeError({}, "Couldn't save.")).toBe("Couldn't save.");
  });
});

describe("tokenExpiry / needsRefresh (when to refresh the login token)", () => {
  // A JWT is three base64url parts: header.payload.signature. Only the payload matters here.
  const tokenExpiringIn = (seconds: number) =>
    `x.${Buffer.from(JSON.stringify({ exp: Math.floor(Date.now() / 1000) + seconds })).toString("base64url")}.x`;

  it("reads the expiry time from the token", () => {
    const token = tokenExpiringIn(600);
    expect(tokenExpiry(token)).toBeGreaterThan(Date.now() / 1000);
  });

  it("does not refresh a token that is valid for a while", () => {
    expect(needsRefresh(tokenExpiringIn(600))).toBe(false);
  });

  it("refreshes a token that expires within 30 seconds, or already has", () => {
    expect(needsRefresh(tokenExpiringIn(10))).toBe(true);
    expect(needsRefresh(tokenExpiringIn(-60))).toBe(true);
  });

  it("refreshes when there is no token or it can't be read", () => {
    expect(needsRefresh(undefined)).toBe(true);
    expect(needsRefresh("not-a-jwt")).toBe(true);
    expect(tokenExpiry("a.%%%.b")).toBeNull();
  });
});
