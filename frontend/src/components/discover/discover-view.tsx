"use client"

import { useRouter, useSearchParams } from "next/navigation"
import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import useSWR from "swr"
import { ArrowRight, Download, Info, Loader2, Search, SlidersHorizontal } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Checkbox } from "@/components/ui/checkbox"
import { Page } from "@/components/layout/page-header"
import { PaperCard } from "@/components/papers/paper-card"
import { CATEGORY, SOURCE_LABEL } from "@/components/papers/meta"
import { api, downloadExport, fetcher } from "@/lib/api"
import type { Project, RelevanceCategory, SearchFilters, SearchResponse } from "@/lib/types"
import { cn } from "@/lib/utils"
import { PipelinePanel, SourcesPanel, YearChart } from "./insights"
import { UnderstandingPanel } from "./understanding-panel"

const EXAMPLES = [
  "Retrieval-augmented generation for multi-hop question answering over enterprise knowledge bases",
  "Does contrastive self-supervised pretraining improve sample efficiency in medical image segmentation?",
  "Graph neural networks for molecular property prediction",
  "Causal effect of minimum wage increases on employment",
]
const ALL_SOURCES = ["semantic_scholar", "arxiv", "openalex", "crossref"]
type Tab = "all" | RelevanceCategory

const STAGES = [
  "Reading your question",
  "Searching Semantic Scholar, arXiv, OpenAlex and Crossref",
  "Merging duplicates across sources",
  "Keyword (BM25) and semantic (pgvector) retrieval",
  "Fusing rankings and reranking with a cross-encoder",
]

function LoadingState() {
  const [elapsed, setElapsed] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setElapsed((e) => e + 1), 1000)
    return () => clearInterval(t)
  }, [])
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div className="space-y-4">
        <div className="rounded-xl border bg-card p-5">
          <div className="flex items-center gap-2 text-sm font-medium">
            <Loader2 className="size-4 animate-spin text-primary" /> Running the discovery pipeline
            <span className="ml-auto font-mono text-xs text-muted-foreground">{elapsed}s</span>
          </div>
          <ol className="mt-3 space-y-1.5 text-sm text-muted-foreground">
            {STAGES.map((s) => (
              <li key={s} className="flex items-center gap-2">
                <span className="size-1.5 rounded-full bg-muted-foreground/40" /> {s}
              </li>
            ))}
          </ol>
          <p className="mt-3 text-xs text-muted-foreground">Usually 10–25 seconds; academic APIs are rate-limited.</p>
        </div>
        {[0, 1, 2].map((i) => (
          <div key={i} className="space-y-3 rounded-xl border bg-card p-5">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-6 w-4/5" />
            <Skeleton className="h-4 w-1/2" />
            <Skeleton className="h-14 w-full" />
          </div>
        ))}
      </div>
      <div className="hidden space-y-4 lg:block">
        <Skeleton className="h-64 rounded-xl" />
        <Skeleton className="h-48 rounded-xl" />
      </div>
    </div>
  )
}

export function DiscoverView() {
  const params = useSearchParams()
  const router = useRouter()
  const [query, setQuery] = useState(params.get("q") ?? "")
  const [showFilters, setShowFilters] = useState(false)
  const [filters, setFilters] = useState<SearchFilters>({ open_access_only: false, sources: ALL_SOURCES })
  const [sort, setSort] = useState("relevance")
  const [projectId, setProjectId] = useState<string>(params.get("project") ?? "none")
  const [data, setData] = useState<SearchResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>("all")
  const { data: projects } = useSWR<Project[]>("/projects", fetcher)
  const ranFor = useRef<string | null>(null)

  const run = useCallback(
    async (q: string, keywords?: string[]) => {
      if (q.trim().length < 3) return
      setLoading(true)
      setError(null)
      setTab("all")
      try {
        const res = await api.post<SearchResponse>("/discovery/search", {
          query: q.trim(),
          keywords,
          filters: {
            ...filters,
            year_from: filters.year_from || null,
            year_to: filters.year_to || null,
            sources: filters.sources?.length === ALL_SOURCES.length ? null : filters.sources,
          },
          sort,
          limit: 40,
          project_id: projectId !== "none" ? projectId : null,
        })
        setData(res)
        const sp = new URLSearchParams({ q: q.trim() })
        if (projectId !== "none") sp.set("project", projectId)
        router.replace(`/discover?${sp}`, { scroll: false })
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setLoading(false)
      }
    },
    [filters, sort, projectId, router],
  )

  useEffect(() => {
    const q = params.get("q")
    if (q && ranFor.current !== q && !data) {
      ranFor.current = q
      run(q)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const counts = useMemo(() => {
    const c: Record<string, number> = { all: data?.results.length ?? 0 }
    data?.results.forEach((r) => (c[r.category] = (c[r.category] ?? 0) + 1))
    return c
  }, [data])
  const visible = data?.results.filter((r) => tab === "all" || r.category === tab) ?? []
  const tabs: Tab[] = ["all", "highly_relevant", "foundational", "recent", "relevant", "related"]

  return (
    <Page wide>
      <section className={cn("transition-all", data || loading ? "pb-6" : "pt-6 pb-10 sm:pt-14")}>
        {!data && !loading && (
          <div className="mb-8 text-center">
            <p className="text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground">Research discovery</p>
            <h1 className="mt-3 font-serif text-4xl tracking-tight text-balance sm:text-5xl">What are you researching?</h1>
            <p className="mx-auto mt-3 max-w-xl text-sm text-muted-foreground">
              Describe a topic or research question in plain language. ResearchLab searches four scholarly indexes,
              merges duplicates and ranks papers by evidence you can inspect.
            </p>
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault()
            run(query)
          }}
          className={cn("mx-auto", data || loading ? "max-w-none" : "max-w-3xl")}
        >
          <div className="relative rounded-2xl border bg-card shadow-[0_10px_40px_-20px_oklch(0.2_0.05_265/0.35)] focus-within:ring-3 focus-within:ring-ring/25">
            <Search className="pointer-events-none absolute top-4.5 left-4 size-5 text-muted-foreground" />
            <textarea
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault()
                  run(query)
                }
              }}
              rows={data || loading ? 1 : 2}
              placeholder="e.g. How can retrieval-augmented generation improve multi-hop reasoning over enterprise knowledge bases?"
              className="block w-full resize-none bg-transparent py-4 pr-32 pl-12 text-[15px] leading-relaxed outline-none placeholder:text-muted-foreground/70"
            />
            <div className="absolute right-2.5 bottom-2.5 flex items-center gap-1.5">
              <Button type="button" variant="ghost" size="icon" className="size-9" aria-label="Filters" onClick={() => setShowFilters((v) => !v)}>
                <SlidersHorizontal className={cn("size-4", showFilters && "text-primary")} />
              </Button>
              <Button type="submit" className="h-9 gap-1.5 rounded-lg px-4" disabled={loading || query.trim().length < 3}>
                {loading ? <Loader2 className="size-4 animate-spin" /> : <ArrowRight className="size-4" />}
                Search
              </Button>
            </div>
          </div>

          {showFilters && (
            <div className="mt-3 grid gap-4 rounded-xl border bg-card p-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <Label className="text-xs">Publication years</Label>
                <div className="flex items-center gap-2">
                  <Input type="number" placeholder="From" value={filters.year_from ?? ""} onChange={(e) => setFilters({ ...filters, year_from: e.target.value ? +e.target.value : null })} />
                  <span className="text-muted-foreground">–</span>
                  <Input type="number" placeholder="To" value={filters.year_to ?? ""} onChange={(e) => setFilters({ ...filters, year_to: e.target.value ? +e.target.value : null })} />
                </div>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Research field</Label>
                <Input placeholder="e.g. Computer Science" value={filters.field ?? ""} onChange={(e) => setFilters({ ...filters, field: e.target.value || null })} />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Author</Label>
                <Input placeholder="Name contains…" value={filters.author ?? ""} onChange={(e) => setFilters({ ...filters, author: e.target.value || null })} />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Venue</Label>
                <Input placeholder="e.g. NeurIPS, ACL" value={filters.venue ?? ""} onChange={(e) => setFilters({ ...filters, venue: e.target.value || null })} />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Sort by</Label>
                <Select value={sort} onValueChange={setSort}>
                  <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="relevance">Relevance</SelectItem>
                    <SelectItem value="year">Newest first</SelectItem>
                    <SelectItem value="citations">Citation count</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">Attach to project</Label>
                <Select value={projectId} onValueChange={setProjectId}>
                  <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="none">No project</SelectItem>
                    {projects?.map((p) => <SelectItem key={p.id} value={p.id}>{p.title}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <Label className="text-xs">Sources</Label>
                <div className="flex flex-wrap gap-x-4 gap-y-2 pt-1">
                  {ALL_SOURCES.map((s) => (
                    <label key={s} className="flex items-center gap-2 text-sm">
                      <Checkbox
                        checked={filters.sources?.includes(s)}
                        onCheckedChange={(v) =>
                          setFilters({ ...filters, sources: v ? [...(filters.sources ?? []), s] : (filters.sources ?? []).filter((x) => x !== s) })
                        }
                      />
                      {SOURCE_LABEL[s]}
                    </label>
                  ))}
                  <label className="ml-auto flex items-center gap-2 text-sm">
                    <Switch checked={!!filters.open_access_only} onCheckedChange={(v) => setFilters({ ...filters, open_access_only: v })} />
                    Open access only
                  </label>
                </div>
              </div>
            </div>
          )}
        </form>

        {!data && !loading && (
          <div className="mx-auto mt-6 flex max-w-3xl flex-wrap justify-center gap-2">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                onClick={() => {
                  setQuery(ex)
                  run(ex)
                }}
                className="rounded-full border bg-card px-3.5 py-1.5 text-left text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
              >
                {ex}
              </button>
            ))}
          </div>
        )}
      </section>

      {error && (
        <div className="mb-6 rounded-xl border border-destructive/30 bg-destructive/5 px-5 py-4 text-sm">
          <p className="font-medium text-destructive">Search failed</p>
          <p className="mt-1 text-muted-foreground">{error}</p>
        </div>
      )}

      {loading && <LoadingState />}

      {data && !loading && (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="min-w-0">
            {data.notices.length > 0 && (
              <div className="mb-4 space-y-1 rounded-lg border bg-muted/40 px-4 py-3 text-xs text-muted-foreground">
                {data.notices.map((n) => (
                  <p key={n} className="flex gap-2"><Info className="mt-px size-3.5 shrink-0" />{n}</p>
                ))}
              </div>
            )}
            <div className="mb-4 flex flex-wrap items-center gap-1.5 border-b pb-3">
              {tabs.map((t) =>
                t === "all" || counts[t] ? (
                  <button
                    key={t}
                    onClick={() => setTab(t)}
                    className={cn(
                      "rounded-full px-3 py-1 text-sm transition-colors",
                      tab === t ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                    )}
                  >
                    {t === "all" ? "All" : CATEGORY[t].label}
                    <span className="ml-1.5 text-xs opacity-70">{counts[t] ?? 0}</span>
                  </button>
                ) : null,
              )}
              <div className="ml-auto flex gap-1.5">
                <Button
                  variant="ghost"
                  size="sm"
                  className="gap-1.5 text-muted-foreground"
                  onClick={() => downloadExport("bibtex", { paper_ids: visible.map((r) => r.paper.id) }).catch((e) => toast.error(e.message))}
                >
                  <Download className="size-3.5" /> BibTeX
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className="gap-1.5 text-muted-foreground"
                  onClick={() => downloadExport("csv", { paper_ids: visible.map((r) => r.paper.id) }).catch((e) => toast.error(e.message))}
                >
                  <Download className="size-3.5" /> CSV
                </Button>
              </div>
            </div>
            {visible.length === 0 ? (
              <div className="rounded-xl border border-dashed px-6 py-14 text-center text-sm text-muted-foreground">
                No papers matched. Try broader keywords, a wider year range, or fewer filters.
              </div>
            ) : (
              <div className="space-y-3">
                {visible.map((r) => <PaperCard key={r.paper.id} result={r} />)}
              </div>
            )}
          </div>
          <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
            <UnderstandingPanel
              key={data.query_id}
              understanding={data.understanding}
              method={data.stats.understanding_method}
              busy={loading}
              onRerun={(kw) => run(data.query, kw)}
            />
            <SourcesPanel data={data} />
            <YearChart results={data.results} />
            <PipelinePanel data={data} />
          </aside>
        </div>
      )}
    </Page>
  )
}
