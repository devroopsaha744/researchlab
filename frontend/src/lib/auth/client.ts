"use client"

import { createAuthClient } from "@neon/auth/next"

// Talks to the same-origin /api/auth/* handler; takes no options by design.
export const authClient = createAuthClient()

// Short-lived (15 min) JWT for the FastAPI backend. Cached so each API call doesn't round-trip to Neon Auth.
let cached: { token: string; exp: number } | null = null
let inflight: Promise<string | null> | null = null

function expiry(token: string): number {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")))
    return typeof payload.exp === "number" ? payload.exp * 1000 : 0
  } catch {
    return 0
  }
}

export async function getApiToken(): Promise<string | null> {
  if (cached && cached.exp - Date.now() > 60_000) return cached.token
  inflight ??= authClient
    .token()
    .then(({ data }) => {
      const token = data?.token ?? null
      cached = token ? { token, exp: expiry(token) } : null
      return token
    })
    .catch(() => null)
    .finally(() => {
      inflight = null
    })
  return inflight
}

export function clearApiToken() {
  cached = null
}
