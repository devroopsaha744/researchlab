import { createNeonAuth } from "@neon/auth/next/server"

// Neon Auth (managed Better Auth) for the Neon branch this app runs against.
export const auth = createNeonAuth({
  baseUrl: process.env.NEON_AUTH_BASE_URL!,
  cookies: { secret: process.env.NEON_AUTH_COOKIE_SECRET! },
})
