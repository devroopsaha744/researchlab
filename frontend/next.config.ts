import type { NextConfig } from "next"

// Same-origin /api/* is proxied to the FastAPI backend, so the browser never needs CORS.
const backend = process.env.BACKEND_URL || "http://localhost:8000"

const nextConfig: NextConfig = {
  turbopack: {
    rules: {
      "*.css": { loaders: ["@tailwindcss/turbopack"] },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }]
  },
}

export default nextConfig
