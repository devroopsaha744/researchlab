"use client"

import Link from "next/link"
import { use } from "react"
import { useRouter } from "next/navigation"
import useSWR from "swr"
import { BookMarked, Clock, Compass, Lightbulb, Plus, ScrollText, Trash2 } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, Page, PageHeader } from "@/components/layout/page-header"
import { CreateDialog } from "@/components/library/create-dialog"
import { Notes } from "@/components/library/notes"
import { api, fetcher } from "@/lib/api"
import type { ProjectDetail } from "@/lib/types"

function Block({ title, icon, children, action }: { title: string; icon: React.ReactNode; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <section className="rounded-xl border bg-card">
      <div className="flex items-center gap-2 border-b px-5 py-3">
        {icon}
        <h2 className="text-sm font-medium">{title}</h2>
        <div className="ml-auto">{action}</div>
      </div>
      <div className="p-4">{children}</div>
    </section>
  )
}

export default function ProjectPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)
  const router = useRouter()
  const { data, error, mutate } = useSWR<ProjectDetail>(`/projects/${id}`, fetcher)
  const p = data?.project
  const searchHref = p ? `/discover?project=${p.id}${p.research_question ? `&q=${encodeURIComponent(p.research_question)}` : ""}` : "/discover"

  return (
    <Page>
      {error && <ErrorState error={error} retry={() => mutate()} />}
      {!data && !error && <Skeleton className="h-28 rounded-xl" />}
      {p && data && (
        <>
          <PageHeader
            eyebrow="Research project"
            title={p.title}
            description={p.scope ? `Scope: ${p.scope}` : undefined}
            actions={
              <>
                <Button asChild className="gap-1.5"><Link href={searchHref}><Compass className="size-4" />Search literature</Link></Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Delete project"
                  onClick={async () => {
                    if (!confirm(`Delete project “${p.title}” and its collections and notes? This cannot be undone.`)) return
                    await api.del(`/projects/${id}`)
                    router.push("/projects")
                  }}
                >
                  <Trash2 className="size-4" />
                </Button>
              </>
            }
          />
          {p.research_question && (
            <blockquote className="mt-6 rounded-xl border-l-2 border-primary bg-accent/40 px-5 py-4 font-serif text-lg leading-relaxed italic">
              {p.research_question}
            </blockquote>
          )}
          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Block
              title="Reading lists"
              icon={<BookMarked className="size-4 text-muted-foreground" />}
              action={
                <CreateDialog
                  trigger={<Button variant="ghost" size="sm" className="h-7 gap-1"><Plus className="size-3.5" />Add</Button>}
                  title="New collection in this project"
                  fields={[{ name: "name", label: "Name", required: true }]}
                  submitLabel="Create"
                  onSubmit={async (v) => {
                    await api.post("/collections", { name: v.name, project_id: id })
                    await mutate()
                  }}
                />
              }
            >
              <ul className="space-y-1">
                {data.collections.map((c) => (
                  <li key={c.id}>
                    <Link href={`/library/${c.id}`} className="flex items-center justify-between rounded-lg px-2 py-2 text-sm hover:bg-muted/60">
                      <span className="truncate">{c.name}</span>
                      <span className="text-xs text-muted-foreground">{c.paper_count} papers · {c.status_counts.completed ?? 0} read</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Block>
            <Block title="Searches in this project" icon={<Clock className="size-4 text-muted-foreground" />}>
              {data.queries.length === 0 ? (
                <p className="text-sm text-muted-foreground">Searches you attach to this project appear here.</p>
              ) : (
                <ul className="space-y-1">
                  {data.queries.map((q) => (
                    <li key={q.id}>
                      <Link href={`/discover?q=${encodeURIComponent(q.query_text)}&project=${id}`} className="flex justify-between gap-3 rounded-lg px-2 py-2 text-sm hover:bg-muted/60">
                        <span className="truncate">{q.query_text}</span>
                        <span className="shrink-0 text-xs text-muted-foreground">{q.result_count}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Block>
            <Block title="Research notes" icon={<ScrollText className="size-4 text-muted-foreground" />}>
              <Notes notes={data.notes} target={{ project_id: id }} onChange={() => mutate()} />
            </Block>
            <Block title="Synthesis, hypotheses & reports" icon={<Lightbulb className="size-4 text-muted-foreground" />}>
              <p className="text-sm text-muted-foreground">
                Literature synthesis, candidate hypotheses, experiment plans and generated reports will live here once the
                Literature Intelligence and Research Assistant modules ship. Each will cite the papers in this project’s reading lists.
              </p>
            </Block>
          </div>
        </>
      )}
    </Page>
  )
}
