import { notFound } from "next/navigation"
import { Suspense } from "react"
import { AuthForm } from "./auth-form"

const MODES = ["sign-in", "sign-up"] as const

export function generateStaticParams() {
  return MODES.map((path) => ({ path }))
}

export default async function AuthPage({ params }: { params: Promise<{ path: string }> }) {
  const { path } = await params
  if (!MODES.includes(path as (typeof MODES)[number])) notFound()

  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <section className="grain relative hidden flex-col justify-between overflow-hidden border-r bg-sidebar p-12 lg:flex">
        <div className="flex items-center gap-2.5">
          <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground shadow-sm">
            <svg viewBox="0 0 24 24" className="size-4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M9 3h6M10 3v6.5L4.8 18.2A1.8 1.8 0 0 0 6.3 21h11.4a1.8 1.8 0 0 0 1.5-2.8L14 9.5V3" />
              <path d="M7.5 15h9" />
            </svg>
          </span>
          <span className="font-serif text-[1.35rem] leading-none tracking-tight">ResearchLab</span>
        </div>
        <div className="max-w-md">
          <p className="font-serif text-3xl leading-snug tracking-tight">
            “Find the papers that matter, and know why they matter.”
          </p>
          <ul className="mt-8 space-y-3 text-sm text-muted-foreground">
            <li>Searches arXiv, OpenAlex, Crossref and Semantic Scholar at once</li>
            <li>Merges duplicates and ranks by evidence, not hype</li>
            <li>Every result links back to its source</li>
          </ul>
        </div>
        <p className="text-xs text-muted-foreground">For researchers, by a researcher.</p>
      </section>
      <section className="flex items-center justify-center p-6 sm:p-12">
        <Suspense>
          <AuthForm mode={path as (typeof MODES)[number]} />
        </Suspense>
      </section>
    </div>
  )
}
