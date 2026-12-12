"use client"

import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { useState } from "react"
import { Loader2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { authClient, clearApiToken } from "@/lib/auth/client"

type Mode = "sign-in" | "sign-up"

// Only same-site paths; "//host" and absolute URLs would turn sign-in into an open redirect.
function safeRedirect(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\") || raw.startsWith("/auth")) return "/"
  return raw
}

function friendly(message: string | undefined, mode: Mode): string {
  const m = (message || "").toLowerCase()
  if (m.includes("invalid email or password") || m.includes("invalid password") || m.includes("credential"))
    return "That email and password don't match. Check them and try again."
  if (m.includes("already exists") || m.includes("already registered"))
    return "An account with this email already exists. Sign in instead."
  if (m.includes("password") && (m.includes("short") || m.includes("least")))
    return "Use a password with at least 8 characters."
  if (m.includes("invalid email")) return "Enter a valid email address."
  return message || (mode === "sign-in" ? "Sign-in failed. Try again." : "Sign-up failed. Try again.")
}

export function AuthForm({ mode }: { mode: Mode }) {
  const router = useRouter()
  const params = useSearchParams()
  const redirectTo = safeRedirect(params.get("redirectTo"))
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [pending, setPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setPending(true)
    clearApiToken()
    const res =
      mode === "sign-in"
        ? await authClient.signIn.email({ email: email.trim(), password })
        : await authClient.signUp.email({ email: email.trim(), password, name: name.trim() || email.split("@")[0] })
    if (res.error) {
      setError(friendly(res.error.message, mode))
      setPending(false)
      return
    }
    router.replace(redirectTo)
    router.refresh()
  }

  const isSignUp = mode === "sign-up"
  const other = isSignUp ? "sign-in" : "sign-up"
  const otherHref = `/auth/${other}${redirectTo !== "/" ? `?redirectTo=${encodeURIComponent(redirectTo)}` : ""}`

  return (
    <div className="w-full max-w-sm">
      <div className="mb-8">
        <h1 className="font-serif text-4xl leading-tight tracking-tight">
          {isSignUp ? "Start your research library" : "Welcome back"}
        </h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {isSignUp
            ? "Save papers, organise projects and keep notes, all in one place that's only yours."
            : "Sign in to pick up where you left off."}
        </p>
      </div>

      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {isSignUp && (
          <div className="space-y-1.5">
            <Label htmlFor="name">Name</Label>
            <Input id="name" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ada Lovelace" />
          </div>
        )}
        <div className="space-y-1.5">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@university.edu"
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            autoComplete={isSignUp ? "new-password" : "current-password"}
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={isSignUp ? "At least 8 characters" : ""}
          />
        </div>

        {error && (
          <p role="alert" className="rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive">
            {error}
          </p>
        )}

        <Button type="submit" className="w-full" disabled={pending || !email || password.length < (isSignUp ? 8 : 1)}>
          {pending && <Loader2 className="size-4 animate-spin" />}
          {isSignUp ? "Create account" : "Sign in"}
        </Button>
      </form>

      <p className="mt-6 text-sm text-muted-foreground">
        {isSignUp ? "Already have an account? " : "New to ResearchLab? "}
        <Link href={otherHref} className="font-medium text-foreground underline-offset-4 hover:underline">
          {isSignUp ? "Sign in" : "Create an account"}
        </Link>
      </p>
    </div>
  )
}
