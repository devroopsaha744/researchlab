"use client"

import Link from "next/link"
import useSWR from "swr"
import { FolderKanban, Plus } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { EmptyState, ErrorState, Page, PageHeader } from "@/components/layout/page-header"
import { CreateDialog } from "@/components/library/create-dialog"
import { api, fetcher } from "@/lib/api"
import type { Project } from "@/lib/types"

const PROJECT_FIELDS = [
  { name: "title", label: "Project title", placeholder: "e.g. Enterprise multi-hop RAG", required: true },
  { name: "research_question", label: "Research question", placeholder: "What do you want to find out?", multiline: true },
  { name: "scope", label: "Scope", placeholder: "Fields, time range, constraints…" },
]

export default function ProjectsPage() {
  const { data, error, mutate } = useSWR<Project[]>("/projects", fetcher)
  return (
    <Page>
      <PageHeader
        eyebrow="Research Projects"
        title="Projects"
        description="Each project keeps its research question, reading lists, searches and notes together — and separate from your other work."
        actions={
          <CreateDialog
            trigger={<Button className="gap-1.5"><Plus className="size-4" />New project</Button>}
            title="New research project"
            fields={PROJECT_FIELDS}
            submitLabel="Create project"
            onSubmit={async (v) => {
              await api.post("/projects", { title: v.title, research_question: v.research_question || null, scope: v.scope || null })
              await mutate()
            }}
          />
        }
      />
      <div className="mt-6">
        {error && <ErrorState error={error} retry={() => mutate()} />}
        {!data && !error && <div className="grid gap-4 sm:grid-cols-2">{[0, 1].map((i) => <Skeleton key={i} className="h-40 rounded-xl" />)}</div>}
        {data?.length === 0 && (
          <EmptyState icon={<FolderKanban className="size-5" />} title="No projects yet" description="Create a project around a research question. It gets its own reading list and search history." />
        )}
        {data && data.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2">
            {data.map((p) => (
              <Link key={p.id} href={`/projects/${p.id}`} className="group rounded-xl border bg-card p-5 transition-shadow hover:shadow-md">
                <h3 className="font-serif text-xl leading-snug group-hover:underline">{p.title}</h3>
                {p.research_question && <p className="mt-2 line-clamp-3 text-sm text-muted-foreground italic">“{p.research_question}”</p>}
                <div className="mt-4 flex gap-4 text-xs text-muted-foreground">
                  <span>{p.paper_count} papers</span>
                  <span>{p.collection_count} collections</span>
                  <span className="ml-auto">Updated {new Date(p.updated_at).toLocaleDateString()}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </Page>
  )
}
