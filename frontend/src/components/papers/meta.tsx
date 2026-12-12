import { FileText, Lock, Unlock } from "lucide-react"
import type { Paper, RelevanceCategory } from "@/lib/types"
import { cn } from "@/lib/utils"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"

export const SOURCE_LABEL: Record<string, string> = {
  semantic_scholar: "Semantic Scholar",
  arxiv: "arXiv",
  openalex: "OpenAlex",
  crossref: "Crossref",
}

export const CATEGORY: Record<RelevanceCategory, { label: string; color: string; hint: string }> = {
  highly_relevant: {
    label: "Highly relevant",
    color: "var(--cat-high)",
    hint: "Cross-encoder relevance ≥ 0.75 and covers the key query concepts.",
  },
  foundational: {
    label: "Foundational",
    color: "var(--cat-found)",
    hint: "Relevant, at least 3 years old, ≥100 citations and in the top 10% most-cited relevant results.",
  },
  recent: { label: "Recent", color: "var(--cat-recent)", hint: "Relevant and published within the last year." },
  relevant: { label: "Relevant", color: "var(--cat-rel)", hint: "Cross-encoder relevance ≥ 0.40." },
  related: {
    label: "Related",
    color: "var(--muted-foreground)",
    hint: "Retrieved for this query but with weak relevance evidence.",
  },
}

export function CategoryBadge({ category }: { category: RelevanceCategory }) {
  const c = CATEGORY[category]
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          className="inline-flex cursor-help items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium"
          style={{ color: c.color, borderColor: `color-mix(in oklch, ${c.color} 35%, transparent)`, background: `color-mix(in oklch, ${c.color} 8%, transparent)` }}
        >
          <span className="size-1.5 rounded-full" style={{ background: c.color }} />
          {c.label}
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-xs">{c.hint}</TooltipContent>
    </Tooltip>
  )
}

export function formatAuthors(p: Paper, max = 4) {
  if (!p.authors.length) return "Authors not reported"
  const names = p.authors.slice(0, max).map((a) => a.name)
  return names.join(", ") + (p.authors.length > max ? ` +${p.authors.length - max}` : "")
}

export function paperLink(p: Paper): string | null {
  if (p.doi) return `https://doi.org/${p.doi}`
  if (p.arxiv_id) return `https://arxiv.org/abs/${p.arxiv_id}`
  return p.url
}

export function AccessIndicator({ paper, className }: { paper: Paper; className?: string }) {
  if (paper.pdf_url)
    return (
      <a
        href={paper.pdf_url}
        target="_blank"
        rel="noreferrer"
        className={cn("inline-flex items-center gap-1 text-xs font-medium text-[var(--cat-high)] hover:underline", className)}
      >
        <FileText className="size-3.5" /> PDF
      </a>
    )
  if (paper.open_access)
    return (
      <span className={cn("inline-flex items-center gap-1 text-xs text-muted-foreground", className)}>
        <Unlock className="size-3.5" /> Open access
      </span>
    )
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className={cn("inline-flex cursor-help items-center gap-1 text-xs text-muted-foreground/80", className)}>
          <Lock className="size-3.5" /> No open PDF
        </span>
      </TooltipTrigger>
      <TooltipContent>No legally accessible PDF was reported by any source.</TooltipContent>
    </Tooltip>
  )
}

export function PublicationStatus({ paper }: { paper: Paper }) {
  if (paper.is_preprint === true)
    return <span className="rounded border border-dashed px-1.5 py-px text-[10px] uppercase tracking-wide text-muted-foreground">Preprint</span>
  if (paper.is_preprint === false)
    return <span className="rounded border px-1.5 py-px text-[10px] uppercase tracking-wide text-muted-foreground">Published</span>
  return null
}

export function fmt(n: number | null | undefined) {
  return n === null || n === undefined ? "—" : n.toLocaleString()
}
