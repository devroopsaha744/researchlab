"use client"

import Link from "next/link"
import { useRouter } from "next/navigation"
import { useState } from "react"
import useSWR from "swr"
import { ArrowRight, BookMarked, Clock, Compass, FolderKanban, Search } from "lucide-react"
import { Pie, PieChart, ResponsiveContainer, Cell } from "recharts"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState, ErrorState, Page } from "@/components/layout/page-header"
import { formatAuthors } from "@/components/papers/meta"
import { fetcher } from "@/lib/api"
import type { Dashboard } from "@/lib/types"

function timeAgo(iso: string) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000
  if (s < 60) return "just now"
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}

function Section({ title, href, children }: { title: string; href?: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border bg-card">
      <div className="flex items-center justify-between border-b px-5 py-3">
        <h2 className="text-sm font-medium">{title}</h2>
        {href && <Link href={href} className="text-xs text-muted-foreground hover:text-foreground">View all →</Link>}
      </div>
      <div className="p-2">{children}</div>
    </section>
  )
}

export default function DashboardPage() {
  const { data, error, mutate } = useSWR<Dashboard>("/dashboard", fetcher)
  const [q, setQ] = useState("")
  const router = useRouter()
  const hour = new Date().getHours()
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"
  const progress = data?.reading_progress
  const totalReading = progress ? progress.unread + progress.reading + progress.completed : 0

  return (
    <Page>
      <div className="relative overflow-hidden rounded-2xl border bg-card px-6 py-8 sm:px-10 sm:py-10">
        <div className="grain pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative">
          <p className="text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground">{greeting}</p>
          <h1 className="mt-2 max-w-2xl font-serif text-3xl leading-tight tracking-tight text-balance sm:text-4xl">
            Find what’s already known — and where the open questions are.
          </h1>
          <form
            className="mt-6 flex max-w-2xl gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (q.trim().length >= 3) router.push(`/discover?q=${encodeURIComponent(q.trim())}`)
            }}
          >
            <div className="relative flex-1">
              <Search className="absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Quick search: a topic or research question…"
                className="h-11 w-full rounded-lg border bg-background pr-3 pl-10 text-sm outline-none focus:ring-3 focus:ring-ring/25"
              />
            </div>
            <Button type="submit" className="h-11 gap-1.5 px-5">Search <ArrowRight className="size-4" /></Button>
          </form>
        </div>
      </div>

      {error && <div className="mt-6"><ErrorState error={error} retry={() => mutate()} /></div>}

      <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["Searches", data?.totals.searches],
          ["Saved papers", data?.totals.saved_papers],
          ["Projects", data?.totals.projects],
          ["Papers indexed", data?.totals.corpus_papers],
        ].map(([label, v]) => (
          <div key={label as string} className="rounded-xl border bg-card px-4 py-3.5">
            <p className="text-xs text-muted-foreground">{label}</p>
            {data ? <p className="mt-1 font-serif text-2xl tabular-nums">{(v as number)?.toLocaleString() ?? 0}</p> : <Skeleton className="mt-2 h-7 w-12" />}
          </div>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Section title="Recently discovered papers" href="/discover">
            {!data ? (
              <div className="space-y-2 p-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-12" />)}</div>
            ) : data.recent_papers.length === 0 ? (
              <EmptyState
                icon={<Compass className="size-5" />}
                title="No discoveries yet"
                description="Run your first search and the top papers will appear here."
                action={<Button asChild size="sm"><Link href="/discover">Discover papers</Link></Button>}
              />
            ) : (
              <ul>
                {data.recent_papers.map((p) => (
                  <li key={p.id}>
                    <Link href={`/papers/${p.id}`} className="block rounded-lg px-3 py-2.5 hover:bg-muted/60">
                      <p className="font-serif text-[1.02rem] leading-snug">{p.title}</p>
                      <p className="mt-0.5 truncate text-xs text-muted-foreground">
                        {formatAuthors(p, 3)} · {p.publication_year ?? "n.d."}{p.venue ? ` · ${p.venue}` : ""}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Recent research activity">
            {!data ? (
              <div className="space-y-2 p-3">{[0, 1].map((i) => <Skeleton key={i} className="h-9" />)}</div>
            ) : data.recent_queries.length === 0 ? (
              <p className="px-3 py-6 text-center text-sm text-muted-foreground">Your searches will be listed here.</p>
            ) : (
              <ul>
                {data.recent_queries.map((qh) => (
                  <li key={qh.id}>
                    <Link href={`/discover?q=${encodeURIComponent(qh.query_text)}`} className="flex items-center gap-3 rounded-lg px-3 py-2 hover:bg-muted/60">
                      <Clock className="size-3.5 shrink-0 text-muted-foreground" />
                      <span className="flex-1 truncate text-sm">{qh.query_text}</span>
                      <span className="shrink-0 text-xs text-muted-foreground">{qh.result_count} papers · {timeAgo(qh.created_at)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>

        <div className="space-y-6">
          <Section title="Reading progress">
            {!data ? (
              <Skeleton className="m-3 h-32" />
            ) : totalReading === 0 ? (
              <p className="px-3 py-6 text-center text-sm text-muted-foreground">Save papers to track what you’ve read.</p>
            ) : (
              <div className="flex items-center gap-4 p-3">
                <div className="size-28 shrink-0">
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie data={[
                        { name: "Completed", v: progress!.completed },
                        { name: "Reading", v: progress!.reading },
                        { name: "Unread", v: progress!.unread },
                      ]} dataKey="v" innerRadius={34} outerRadius={52} stroke="none" startAngle={90} endAngle={-270}>
                        <Cell fill="var(--chart-2)" /><Cell fill="var(--chart-1)" /><Cell fill="var(--muted)" />
                      </Pie>
                    </PieChart>
                  </ResponsiveContainer>
                </div>
                <ul className="space-y-1.5 text-sm">
                  <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-[var(--chart-2)]" />Completed <b className="ml-auto pl-3 tabular-nums">{progress!.completed}</b></li>
                  <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-[var(--chart-1)]" />Reading <b className="ml-auto pl-3 tabular-nums">{progress!.reading}</b></li>
                  <li className="flex items-center gap-2"><span className="size-2 rounded-full bg-muted-foreground/30" />Unread <b className="ml-auto pl-3 tabular-nums">{progress!.unread}</b></li>
                </ul>
              </div>
            )}
          </Section>

          <Section title="Research projects" href="/projects">
            {!data ? <Skeleton className="m-3 h-16" /> : data.projects.length === 0 ? (
              <div className="px-3 py-5 text-center">
                <p className="text-sm text-muted-foreground">Organise papers around a research question.</p>
                <Button asChild variant="outline" size="sm" className="mt-3"><Link href="/projects">New project</Link></Button>
              </div>
            ) : (
              <ul>
                {data.projects.map((p) => (
                  <li key={p.id}>
                    <Link href={`/projects/${p.id}`} className="flex items-start gap-3 rounded-lg px-3 py-2 hover:bg-muted/60">
                      <FolderKanban className="mt-0.5 size-4 shrink-0 text-primary" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">{p.title}</p>
                        <p className="text-xs text-muted-foreground">{p.paper_count} papers</p>
                      </div>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>

          <Section title="Collections" href="/library">
            {!data ? <Skeleton className="m-3 h-16" /> : data.collections.length === 0 ? (
              <p className="px-3 py-5 text-center text-sm text-muted-foreground">No collections yet.</p>
            ) : (
              <ul>
                {data.collections.map((c) => (
                  <li key={c.id}>
                    <Link href={`/library/${c.id}`} className="flex items-center gap-3 rounded-lg px-3 py-2 hover:bg-muted/60">
                      <BookMarked className="size-4 shrink-0 text-muted-foreground" />
                      <span className="flex-1 truncate text-sm">{c.name}</span>
                      <span className="text-xs text-muted-foreground">{c.paper_count}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Section>
        </div>
      </div>
    </Page>
  )
}
