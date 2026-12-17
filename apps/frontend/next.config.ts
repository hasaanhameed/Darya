import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false, // the development button covers part of the river list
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
