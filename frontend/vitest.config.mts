// Vitest: unit tests for small, pure functions (files named *.test.ts in src/).
// Run with `npm run test`. Browser flows are tested separately with Playwright (e2e/).
import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

const src = fileURLToPath(new URL("./src", import.meta.url));

export default defineConfig({
  resolve: {
    alias: {
      "@": src, // same "@/..." imports as the app (tsconfig.json)
      // "server-only" throws when imported outside a Next.js server. Tests are plain Node, so it's
      // replaced with an empty module here.
      "server-only": fileURLToPath(new URL("./src/test/empty.ts", import.meta.url)),
    },
  },
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
  },
});
