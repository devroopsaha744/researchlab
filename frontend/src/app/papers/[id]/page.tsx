"use client"

import Link from "next/link"
import { use } from "react"
import useSWR from "swr"
import { ArrowLeft, Copy, ExternalLink, FileText } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { ErrorState, Page } from "@/components/layout/page-header"
import { Notes } from "@/components/library/notes"
import { AccessIndicator, PublicationStatus, SOURCE_LABEL, fmt, paperLink } from "@/components/papers/meta"
import { SaveToCollection } from "@/components/papers/save-to-collection"
import { api, fetcher } from "@/lib/api"
import type { PaperDetail } from "@/lib/types"

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[120px_1fr] gap-3 py-2 text-sm">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  )
}
const NR = <span className="text-muted-foreground italic">Not reported</span>

export default function PaperPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)
  const { data, error, mutate } = useSWR<PaperDetail>(`/papers/${id}`, fetcher)
  const p = data?.paper

  return (
    <Page>
      <Link href="/discover" className="mb-6 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> Back to discovery
      </Link>
      {error && <ErrorState error={error} retry={() => mutate()} />}
      {!data && !error && <div className="space-y-3"><Skeleton className="h-10 w-3/4" /><Skeleton className="h-5 w-1/2" /><Skeleton className="h-40" /></div>}
      {p && (
        <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_320px]">
          <article>
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <PublicationStatus paper={p} />
              {p.publication_type && <span className="capitalize">{p.publication_type.replace(/[-_]/g, " ")}</span>}
              {p.fields_of_study.slice(0, 3).map((f) => <span key={f} className="rounded bg-muted px-1.5 py-0.5">{f}</span>)}
            </div>
            <h1 className="mt-3 font-serif text-3xl leading-tight tracking-tight text-balance sm:text-4xl">{p.title}</h1>
            <p className="mt-3 text-sm leading-relaxed">
              {p.authors.length ? p.authors.map((a, i) => (
                <span key={i}>{a.name}{a.affiliation && <span className="text-muted-foreground"> ({a.affiliation})</span>}{i < p.authors.length - 1 ? ", " : ""}</span>
              )) : NR}
            </p>
            <div className="mt-5 flex flex-wrap gap-2">
              <SaveToCollection paperId={p.id} savedIds={data.collections.map((c) => c.collection_id)} size="default" onSaved={() => mutate()} />
              {p.pdf_url && <Button asChild variant="outline" className="gap-1.5"><a href={p.pdf_url} target="_blank" rel="noreferrer"><FileText className="size-4" />Open PDF</a></Button>}
              {paperLink(p) && <Button asChild variant="outline" className="gap-1.5"><a href={paperLink(p)!} target="_blank" rel="noreferrer"><ExternalLink className="size-4" />Original record</a></Button>}
              <Button
                variant="ghost"
                className="gap-1.5"
                onClick={async () => {
                  const bib = await api.post<string>("/papers/export/bibtex", { paper_ids: [p.id] })
                  await navigator.clipboard.writeText(bib)
                  toast.success("BibTeX copied")
                }}
              >
                <Copy className="size-4" /> Copy BibTeX
              </Button>
            </div>

            {p.tldr && (
              <div className="mt-8 rounded-xl border-l-2 border-primary bg-accent/40 px-4 py-3">
                <p className="text-[11px] font-medium uppercase tracking-wide text-accent-foreground">TL;DR · Semantic Scholar</p>
                <p className="mt-1 text-sm">{p.tldr}</p>
              </div>
            )}

            <section className="mt-8">
              <h2 className="mb-2 text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">Abstract</h2>
              {p.abstract ? (
                <p className="font-serif text-[1.08rem] leading-[1.75] text-foreground/90">{p.abstract}</p>
              ) : (
                <p className="text-sm italic text-muted-foreground">None of the indexed sources provided an abstract for this paper.</p>
              )}
            </section>

            <section className="mt-10 rounded-xl border border-dashed p-5">
              <h2 className="font-medium">Full-text reading & structured analysis</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Section-level reading (methods, results, limitations) with page-referenced extraction is the next milestone
                (Literature Intelligence). It will only run on legally accessible PDFs{p.pdf_url ? " — this paper has one." : "; no open PDF is reported for this paper."}
              </p>
            </section>

            <section className="mt-10">
              <h2 className="mb-3 text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">Your notes</h2>
              <Notes notes={data.notes} target={{ paper_id: p.id }} onChange={() => mutate()} />
            </section>
          </article>

          <aside className="space-y-4 lg:sticky lg:top-6 lg:self-start">
            <div className="rounded-xl border bg-card p-4">
              <h3 className="mb-1 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">Metadata</h3>
              <dl className="divide-y">
                <Meta label="Published">{p.publication_date ?? p.publication_year ?? NR}</Meta>
                <Meta label="Venue">{p.venue ?? NR}</Meta>
                <Meta label="Citations">{p.citation_count !== null ? fmt(p.citation_count) : NR}{p.influential_citation_count ? <span className="text-muted-foreground"> · {fmt(p.influential_citation_count)} influential</span> : null}</Meta>
                <Meta label="References">{p.reference_count !== null ? fmt(p.reference_count) : NR}</Meta>
                <Meta label="Access"><AccessIndicator paper={p} /></Meta>
                <Meta label="DOI">{p.doi ? <a className="text-primary hover:underline" href={`https://doi.org/${p.doi}`} target="_blank" rel="noreferrer">{p.doi}</a> : NR}</Meta>
                <Meta label="arXiv">{p.arxiv_id ? <a className="text-primary hover:underline" href={`https://arxiv.org/abs/${p.arxiv_id}`} target="_blank" rel="noreferrer">{p.arxiv_id}</a> : NR}</Meta>
                <Meta label="Indexed">{new Date(p.created_at).toLocaleDateString()}</Meta>
              </dl>
              <p className="mt-2 text-[11px] text-muted-foreground">Citation counts measure attention, not correctness or quality.</p>
            </div>
            <div className="rounded-xl border bg-card p-4">
              <h3 className="mb-2 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">Provenance</h3>
              <ul className="space-y-1.5">
                {p.sources.map((s) => (
                  <li key={s.source + s.external_id} className="flex items-center justify-between gap-2 text-sm">
                    <span>{SOURCE_LABEL[s.source] ?? s.source}</span>
                    {s.url ? <a href={s.url} target="_blank" rel="noreferrer" className="truncate font-mono text-xs text-primary hover:underline">{s.external_id}</a> : <span className="font-mono text-xs">{s.external_id}</span>}
                  </li>
                ))}
              </ul>
            </div>
            {data.collections.length > 0 && (
              <div className="rounded-xl border bg-card p-4">
                <h3 className="mb-2 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">In your collections</h3>
                <ul className="space-y-1">
                  {data.collections.map((c) => (
                    <li key={c.collection_id}><Link href={`/library/${c.collection_id}`} className="flex justify-between text-sm hover:underline"><span className="truncate">{c.name}</span><span className="text-xs capitalize text-muted-foreground">{c.status}</span></Link></li>
                  ))}
                </ul>
              </div>
            )}
            {p.concepts.length > 0 && (
              <div className="rounded-xl border bg-card p-4">
                <h3 className="mb-2 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">Topics (from sources)</h3>
                <div className="flex flex-wrap gap-1.5">{p.concepts.slice(0, 12).map((c) => <span key={c} className="rounded-md bg-muted px-2 py-0.5 text-xs">{c}</span>)}</div>
              </div>
            )}
          </aside>
        </div>
      )}
    </Page>
  )
}
