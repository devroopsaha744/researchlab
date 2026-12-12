"use client"

import { Bar, BarChart, ResponsiveContainer, Tooltip as RTooltip, XAxis, YAxis } from "recharts"
import { AlertTriangle, CheckCircle2, Cpu, Layers } from "lucide-react"
import type { RankedPaper, SearchResponse } from "@/lib/types"
import { SOURCE_LABEL } from "@/components/papers/meta"

export function Panel({ title, icon, children }: { title: string; icon?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border bg-card p-4">
      <h3 className="mb-3 flex items-center gap-2 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground">
        {icon}
        {title}
      </h3>
      {children}
    </section>
  )
}

export function SourcesPanel({ data }: { data: SearchResponse }) {
  return (
    <Panel title="Sources" icon={<Layers className="size-3.5" />}>
      <ul className="space-y-2">
        {data.sources.map((s) => (
          <li key={s.source} className="flex items-start gap-2 text-sm">
            {s.ok ? (
              <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-[var(--cat-high)]" />
            ) : (
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[var(--cat-found)]" />
            )}
            <div className="min-w-0 flex-1">
              <div className="flex justify-between gap-2">
                <span>{SOURCE_LABEL[s.source] ?? s.source}</span>
                <span className="font-mono text-xs tabular-nums text-muted-foreground">
                  {s.ok ? `${s.count} · ${(s.duration_ms / 1000).toFixed(1)}s` : "unavailable"}
                </span>
              </div>
              {s.error && <p className="mt-0.5 text-xs text-muted-foreground">{s.error}</p>}
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-3 grid grid-cols-3 gap-2 border-t pt-3 text-center">
        <Stat label="retrieved" value={data.stats.candidates_raw} />
        <Stat label="duplicates" value={data.stats.duplicates_merged} />
        <Stat label="unique" value={data.stats.after_filters} />
      </div>
    </Panel>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="font-serif text-xl tabular-nums">{value}</div>
      <div className="text-[10px] uppercase tracking-wide text-muted-foreground">{label}</div>
    </div>
  )
}

const STAGE_LABEL: Record<string, string> = {
  understanding: "Understand",
  retrieval: "Retrieve",
  dedup: "Dedupe",
  persist: "Store",
  corpus: "Corpus",
  semantic: "Embed",
  keyword: "BM25",
  rerank: "Rerank",
}

export function PipelinePanel({ data }: { data: SearchResponse }) {
  const rows = Object.entries(data.stats.stage_ms).map(([k, v]) => ({ stage: STAGE_LABEL[k] ?? k, s: +(v / 1000).toFixed(2) }))
  const total = rows.reduce((a, r) => a + r.s, 0)
  return (
    <Panel title="Ranking pipeline" icon={<Cpu className="size-3.5" />}>
      <dl className="space-y-1.5 text-xs">
        <Row k="Query" v={data.stats.understanding_method.startsWith("claude") ? `Claude (${data.stats.understanding_method.split(":")[1]})` : "Deterministic parser"} />
        <Row k="Keyword" v="BM25 + Postgres FTS" />
        <Row k="Semantic" v={data.stats.semantic_method.replace("pgvector cosine ", "pgvector ").replace("fastembed:", "")} />
        <Row k="Fusion" v="Reciprocal Rank Fusion (k=60)" />
        <Row k="Rerank" v={data.stats.rerank_method.replace("fastembed:", "").replace("cross-encoder ", "")} />
      </dl>
      <div className="mt-3 h-36 border-t pt-2">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 8, top: 4, bottom: 0 }}>
            <XAxis type="number" hide />
            <YAxis type="category" dataKey="stage" width={62} tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
            <RTooltip
              cursor={{ fill: "var(--muted)" }}
              contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12 }}
              formatter={(v) => [`${v}s`, "time"]}
            />
            <Bar dataKey="s" fill="var(--chart-1)" radius={[0, 3, 3, 0]} barSize={9} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="text-right font-mono text-[11px] text-muted-foreground">{total.toFixed(1)}s total</p>
    </Panel>
  )
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-muted-foreground">{k}</dt>
      <dd className="truncate text-right" title={v}>{v}</dd>
    </div>
  )
}

export function YearChart({ results }: { results: RankedPaper[] }) {
  const counts = new Map<number, number>()
  for (const r of results) if (r.paper.publication_year) counts.set(r.paper.publication_year, (counts.get(r.paper.publication_year) ?? 0) + 1)
  const years = [...counts.keys()].sort()
  if (years.length < 2) return null
  const data = []
  for (let y = years[0]; y <= years[years.length - 1]; y++) data.push({ year: y, n: counts.get(y) ?? 0 })
  return (
    <Panel title="Publication years">
      <div className="h-28">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ left: -28, right: 0, top: 4, bottom: 0 }}>
            <XAxis dataKey="year" tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
            <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
            <RTooltip
              cursor={{ fill: "var(--muted)" }}
              contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12 }}
              formatter={(v) => [v, "papers"]}
            />
            <Bar dataKey="n" fill="var(--chart-2)" radius={[3, 3, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Panel>
  )
}
