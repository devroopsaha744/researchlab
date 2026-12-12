import { auth } from "@/lib/auth/server"

// Every page needs a signed-in user. /api/auth/* and the /auth/* sign-in views are public by default.
// The backend API (/api/* rewrite) does its own JWT check, so it is excluded here.
export default auth.middleware({ loginUrl: "/auth/sign-in" })

export const config = {
  matcher: ["/((?!api/(?!auth)|_next/static|_next/image|favicon.ico).*)"],
}
