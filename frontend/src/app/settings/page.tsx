"use client"

import useSWR from "swr"
import { CheckCircle2, CircleDashed } from "lucide-react"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, Page, PageHeader } from "@/components/layout/page-header"
import { ThemeToggle } from "@/components/layout/app-shell"
import { fetcher } from "@/lib/api"
import type { SystemStatus } from "@/lib/types"

function Row({ ok, label, detail, hint }: { ok: boolean; label: string; detail?: string | null; hint?: string }) {
  return (
    <li className="flex items-start gap-3 py-3">
      {ok ? <CheckCircle2 className="mt-0.5 size-4 text-[var(--cat-high)]" /> : <CircleDashed className="mt-0.5 size-4 text-muted-foreground" />}
      <div className="flex-1">
        <p className="text-sm font-medium">{label}</p>
        {detail && <p className="font-mono text-xs text-muted-foreground">{detail}</p>}
        {!ok && hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </div>
    </li>
  )
}

export default function SettingsPage() {
  const { data, error, mutate } = useSWR<SystemStatus>("/system/status", fetcher)
  return (
    <Page>
      <PageHeader eyebrow="Settings" title="Workspace & integrations" description="Integrations are configured on the server with environment variables. Missing keys degrade gracefully." />
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border bg-card px-5 py-2">
          <h2 className="pt-3 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">AI & ranking</h2>
          {error && <ErrorState error={error} retry={() => mutate()} />}
          {!data && !error && <Skeleton className="my-3 h-32" />}
          {data && (
            <ul className="divide-y">
              <Row ok={data.llm.enabled} label="Claude query understanding" detail={data.llm.model} hint="Set ANTHROPIC_API_KEY. Without it a deterministic keyword parser is used." />
              <Row ok={data.embeddings.enabled} label="Semantic embeddings" detail={data.embeddings.model} />
              <Row ok={data.reranker.enabled} label="Cross-encoder reranker" detail={data.reranker.model} />
            </ul>
          )}
        </section>
        <section className="rounded-xl border bg-card px-5 py-2">
          <h2 className="pt-3 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">Academic sources</h2>
          {data && (
            <ul className="divide-y">
              <Row ok={!!data.sources.semantic_scholar.api_key} label="Semantic Scholar" detail={data.sources.semantic_scholar.api_key ? "API key configured" : "shared public pool"} hint="Unauthenticated requests are often throttled (HTTP 429). Request a free key at semanticscholar.org/product/api and set SEMANTIC_SCHOLAR_API_KEY." />
              <Row ok label="arXiv" detail="public API, 1 request / 3 s" />
              <Row ok label="OpenAlex" detail={data.sources.openalex.polite_pool ? "polite pool" : "common pool"} />
              <Row ok label="Crossref" detail={data.sources.crossref.polite_pool ? "polite pool" : "public pool"} />
            </ul>
          )}
        </section>
        <section className="rounded-xl border bg-card p-5">
          <h2 className="text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">Appearance</h2>
          <div className="mt-3 flex items-center justify-between text-sm">Light / dark theme <ThemeToggle /></div>
        </section>
      </div>
    </Page>
  )
}
