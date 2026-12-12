"use client"

import { useState } from "react"
import { Brain, Plus, RotateCw, X } from "lucide-react"
import type { QueryUnderstanding } from "@/lib/types"
import { Button } from "@/components/ui/button"
import { Panel } from "./insights"

export function UnderstandingPanel({
  understanding, method, onRerun, busy,
}: { understanding: QueryUnderstanding; method: string; onRerun: (keywords: string[]) => void; busy: boolean }) {
  const [keywords, setKeywords] = useState(understanding.keywords)
  const [draft, setDraft] = useState("")
  const changed = keywords.join("|") !== understanding.keywords.join("|")

  return (
    <Panel title="How we read your question" icon={<Brain className="size-3.5" />}>
      <p className="font-serif text-lg leading-snug">{understanding.main_topic}</p>
      <p className="mt-0.5 text-xs text-muted-foreground">
        {understanding.scope}
        {method.startsWith("claude") ? "" : " · keyword parser"}
      </p>

      {understanding.research_questions.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-foreground/85">
          {understanding.research_questions.map((q) => <li key={q} className="italic">“{q}”</li>)}
        </ul>
      )}

      {understanding.concepts.length > 0 && (
        <div className="mt-3">
          <p className="mb-1.5 text-[11px] uppercase tracking-wide text-muted-foreground">Concepts</p>
          <div className="flex flex-wrap gap-1.5">
            {understanding.concepts.map((c) => (
              <span key={c} className="rounded-md bg-muted px-2 py-0.5 text-xs">{c}</span>
            ))}
          </div>
        </div>
      )}

      <div className="mt-3">
        <p className="mb-1.5 text-[11px] uppercase tracking-wide text-muted-foreground">Search keywords · editable</p>
        <div className="flex flex-wrap gap-1.5">
          {keywords.map((k) => (
            <span key={k} className="inline-flex items-center gap-1 rounded-md border bg-background py-0.5 pr-1 pl-2 text-xs">
              {k}
              <button aria-label={`Remove ${k}`} onClick={() => setKeywords(keywords.filter((x) => x !== k))} className="rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground">
                <X className="size-3" />
              </button>
            </span>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault()
              const v = draft.trim()
              if (v && !keywords.includes(v)) setKeywords([...keywords, v])
              setDraft("")
            }}
            className="inline-flex items-center"
          >
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="add keyword"
              className="h-6 w-28 rounded-md border border-dashed bg-transparent px-2 text-xs outline-none focus:border-ring"
            />
            <button type="submit" className="sr-only"><Plus /></button>
          </form>
        </div>
        {changed && (
          <Button size="sm" className="mt-3 w-full gap-1.5" disabled={busy || keywords.length === 0} onClick={() => onRerun(keywords)}>
            <RotateCw className="size-3.5" /> Search again with these keywords
          </Button>
        )}
      </div>

      {understanding.expanded_queries.length > 0 && (
        <div className="mt-3 border-t pt-3">
          <p className="mb-1 text-[11px] uppercase tracking-wide text-muted-foreground">Expanded queries</p>
          <ul className="space-y-0.5 text-xs text-muted-foreground">
            {understanding.expanded_queries.map((q) => <li key={q}>→ {q}</li>)}
          </ul>
        </div>
      )}
    </Panel>
  )
}
