import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // "/" has no page of its own: send visitors to the ticket list.
  async redirects() {
    return [{ source: "/", destination: "/tickets", permanent: false }];
  },
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
