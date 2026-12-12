import Link from "next/link"
import { Check, Circle } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Page, PageHeader } from "./page-header"

export function Roadmap({ eyebrow, title, description, items, phase }: { eyebrow: string; title: string; description: string; items: string[]; phase: string }) {
  return (
    <Page>
      <PageHeader eyebrow={eyebrow} title={title} description={description} />
      <div className="mt-8 grid gap-6 md:grid-cols-[1fr_280px]">
        <div className="rounded-xl border bg-card p-6">
          <p className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">{phase} · not built yet</p>
          <ul className="mt-4 space-y-3">
            {items.map((i) => (
              <li key={i} className="flex gap-3 text-sm"><Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground/50" />{i}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-xl border bg-card p-6 text-sm">
          <p className="font-medium">Available now</p>
          <ul className="mt-3 space-y-2 text-muted-foreground">
            {["Multi-source discovery", "Hybrid ranking with explanations", "Collections, notes, tags", "BibTeX & CSV export"].map((x) => (
              <li key={x} className="flex gap-2"><Check className="size-4 text-[var(--cat-high)]" />{x}</li>
            ))}
          </ul>
          <Button asChild className="mt-5 w-full"><Link href="/discover">Discover papers</Link></Button>
        </div>
      </div>
    </Page>
  )
}
