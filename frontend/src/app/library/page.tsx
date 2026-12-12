"use client"

import Link from "next/link"
import useSWR from "swr"
import { BookMarked, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState, ErrorState, Page, PageHeader } from "@/components/layout/page-header"
import { CreateDialog } from "@/components/library/create-dialog"
import { api, fetcher } from "@/lib/api"
import type { Collection, Project } from "@/lib/types"

export default function LibraryPage() {
  const { data, error, mutate } = useSWR<Collection[]>("/collections", fetcher)
  const { data: projects } = useSWR<Project[]>("/projects", fetcher)
  const projectName = (id: string | null) => projects?.find((p) => p.id === id)?.title

  return (
    <Page>
      <PageHeader
        eyebrow="My Library"
        title="Collections"
        description="Saved papers, organised your way. Track reading status, tag papers, and export citations."
        actions={
          <CreateDialog
            trigger={<Button className="gap-1.5"><Plus className="size-4" />New collection</Button>}
            title="New collection"
            fields={[
              { name: "name", label: "Name", placeholder: "e.g. Multi-hop QA benchmarks", required: true },
              { name: "description", label: "Description", multiline: true },
            ]}
            submitLabel="Create collection"
            onSubmit={async (v) => {
              await api.post("/collections", { name: v.name, description: v.description || null })
              await mutate()
            }}
          />
        }
      />
      <div className="mt-6">
        {error && <ErrorState error={error} retry={() => mutate()} />}
        {!data && !error && <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-36 rounded-xl" />)}</div>}
        {data?.length === 0 && (
          <EmptyState
            icon={<BookMarked className="size-5" />}
            title="Your library is empty"
            description="Save papers from search results, or create a collection to start a reading list."
            action={<Button asChild><Link href="/discover">Discover papers</Link></Button>}
          />
        )}
        {data && data.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {data.map((c) => {
              const done = c.status_counts.completed ?? 0
              const reading = c.status_counts.reading ?? 0
              return (
                <Link key={c.id} href={`/library/${c.id}`} className="group flex flex-col rounded-xl border bg-card p-5 transition-shadow hover:shadow-md">
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="font-serif text-lg leading-snug group-hover:underline">{c.name}</h3>
                    <span className="rounded-full bg-muted px-2 py-0.5 text-xs tabular-nums">{c.paper_count}</span>
                  </div>
                  {projectName(c.project_id) && <p className="mt-1 text-xs text-primary">{projectName(c.project_id)}</p>}
                  {c.description && <p className="mt-2 line-clamp-2 text-sm text-muted-foreground">{c.description}</p>}
                  <div className="mt-auto pt-4">
                    <div className="flex h-1.5 overflow-hidden rounded-full bg-muted">
                      <div className="bg-[var(--chart-2)]" style={{ width: `${c.paper_count ? (done / c.paper_count) * 100 : 0}%` }} />
                      <div className="bg-[var(--chart-1)]" style={{ width: `${c.paper_count ? (reading / c.paper_count) * 100 : 0}%` }} />
                    </div>
                    <p className="mt-1.5 text-xs text-muted-foreground">{done} read · {reading} reading · {c.paper_count - done - reading} unread</p>
                  </div>
                </Link>
              )
            })}
          </div>
        )}
      </div>
    </Page>
  )
}
