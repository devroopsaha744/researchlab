"use client"

import Link from "next/link"
import { useState } from "react"
import { ChevronDown, ExternalLink, Quote, Sparkles } from "lucide-react"
import type { RankedPaper } from "@/lib/types"
import { cn } from "@/lib/utils"
import { AccessIndicator, CategoryBadge, PublicationStatus, SOURCE_LABEL, fmt, formatAuthors, paperLink } from "./meta"
import { SaveToCollection } from "./save-to-collection"

export function RelevanceMeter({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  return (
    <div className="flex items-center gap-2" title={`Relevance ${value.toFixed(2)}`}>
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-muted">
        <div className="h-full rounded-full bg-primary/80" style={{ width: `${pct}%` }} />
      </div>
      <span className="w-7 text-right font-mono text-[11px] tabular-nums text-muted-foreground">{pct}</span>
    </div>
  )
}

export function PaperCard({ result }: { result: RankedPaper }) {
  const { paper, signals } = result
  const [expanded, setExpanded] = useState(false)
  const link = paperLink(paper)
  const abstract = paper.abstract || paper.tldr

  return (
    <article className="group rounded-xl border bg-card p-5 transition-shadow hover:shadow-[0_1px_0_0_var(--border),0_8px_24px_-12px_oklch(0.2_0.02_265/0.18)]">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-muted-foreground">
        <span className="font-mono tabular-nums">#{result.rank}</span>
        <CategoryBadge category={result.category} />
        <RelevanceMeter value={result.relevance_score} />
        <PublicationStatus paper={paper} />
        <span className="ml-auto hidden items-center gap-1 sm:flex">
          {[...new Set(paper.sources.map((s) => s.source))].map((s) => (
            <span key={s} className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium">{SOURCE_LABEL[s] ?? s}</span>
          ))}
        </span>
      </div>

      <Link href={`/papers/${paper.id}`} className="mt-3 block">
        <h3 className="font-serif text-[1.22rem] leading-snug tracking-tight text-balance decoration-primary/40 underline-offset-4 group-hover:underline">
          {paper.title}
        </h3>
      </Link>
      <p className="mt-1.5 text-[13px] text-muted-foreground">
        <span className="text-foreground/80">{formatAuthors(paper)}</span>
        <span className="mx-1.5">·</span>
        {paper.publication_year ?? "Year not reported"}
        {paper.venue && (
          <>
            <span className="mx-1.5">·</span>
            <span className="italic">{paper.venue}</span>
          </>
        )}
      </p>

      {abstract ? (
        <p className={cn("mt-3 text-sm leading-relaxed text-foreground/85", !expanded && "line-clamp-3")}>{abstract}</p>
      ) : (
        <p className="mt-3 text-sm italic text-muted-foreground">No abstract available from the indexed sources.</p>
      )}

      <div className="mt-3 rounded-lg bg-accent/50 px-3.5 py-2.5">
        <p className="mb-1 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-accent-foreground">
          <Sparkles className="size-3" /> Why this matches
        </p>
        <ul className="space-y-0.5 text-[13px] text-foreground/80">
          {result.explanation.slice(0, expanded ? undefined : 2).map((e) => (
            <li key={e} className="flex gap-2">
              <span className="mt-2 size-1 shrink-0 rounded-full bg-accent-foreground/50" />
              {e}
            </li>
          ))}
        </ul>
        {expanded && (
          <dl className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1 border-t border-accent-foreground/10 pt-2.5 font-mono text-[11px] text-muted-foreground sm:grid-cols-4">
            <div><dt>rerank</dt><dd className="text-foreground">{signals.rerank_score?.toFixed(3) ?? "—"}</dd></div>
            <div><dt>cosine</dt><dd className="text-foreground">{signals.semantic_similarity?.toFixed(3) ?? "—"}</dd></div>
            <div><dt>bm25</dt><dd className="text-foreground">{signals.bm25_score?.toFixed(2) ?? "—"}</dd></div>
            <div><dt>rrf rank</dt><dd className="text-foreground">{signals.fused_rank !== null ? signals.fused_rank + 1 : "—"}</dd></div>
          </dl>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
        <span className="inline-flex items-center gap-1 text-muted-foreground">
          <Quote className="size-3.5" /> {paper.citation_count === null ? "Citations not reported" : `${fmt(paper.citation_count)} citations`}
        </span>
        <AccessIndicator paper={paper} />
        {link && (
          <a href={link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground">
            <ExternalLink className="size-3.5" />
            {paper.doi ? `doi:${paper.doi}` : paper.arxiv_id ? `arXiv:${paper.arxiv_id}` : "Source"}
          </a>
        )}
        <div className="ml-auto flex items-center gap-2">
          <button
            onClick={() => setExpanded((v) => !v)}
            className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground"
          >
            {expanded ? "Less" : "More"}
            <ChevronDown className={cn("size-3.5 transition-transform", expanded && "rotate-180")} />
          </button>
          <SaveToCollection paperId={paper.id} savedIds={result.saved_collection_ids} />
        </div>
      </div>
    </article>
  )
}
