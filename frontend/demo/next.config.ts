import path from "node:path"
import type { NextConfig } from "next"

// The public demo: only the benefits pages, exported as static files. The other template pages and the API bridge stay out.
const root = path.resolve(import.meta.dirname, "..")
const nextConfig: NextConfig = { output: "export", agentRules: false, turbopack: { root }, outputFileTracingRoot: root }

export default nextConfig
