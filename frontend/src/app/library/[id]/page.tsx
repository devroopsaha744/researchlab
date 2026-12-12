"use client"

import Link from "next/link"
import { use, useState } from "react"
import { useRouter } from "next/navigation"
import useSWR from "swr"
import { Download, MessageSquareText, MoreHorizontal, Tag, Trash2, X } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu"
import { EmptyState, ErrorState, Page, PageHeader } from "@/components/layout/page-header"
import { AccessIndicator, PublicationStatus, fmt, formatAuthors } from "@/components/papers/meta"
import { api, downloadExport, fetcher } from "@/lib/api"
import type { CollectionDetail, CollectionItem, ReadingStatus } from "@/lib/types"
import { cn } from "@/lib/utils"

const STATUS_STYLE: Record<ReadingStatus, string> = {
  unread: "text-muted-foreground",
  reading: "text-[var(--cat-recent)]",
  completed: "text-[var(--cat-high)]",
}

function ItemRow({ item, collectionId, onChange }: { item: CollectionItem; collectionId: string; onChange: () => void }) {
  const [tag, setTag] = useState("")
  const p = item.paper
  async function patch(body: { status?: ReadingStatus; tags?: string[] }) {
    try {
      await api.patch(`/collections/${collectionId}/papers/${p.id}`, body)
      onChange()
    } catch (e) {
      toast.error((e as Error).message)
    }
  }
  return (
    <li className="rounded-xl border bg-card p-4 sm:p-5">
      <div className="flex gap-4">
        <div className="min-w-0 flex-1">
          <Link href={`/papers/${p.id}`} className="font-serif text-[1.08rem] leading-snug hover:underline">{p.title}</Link>
          <p className="mt-1 text-xs text-muted-foreground">
            {formatAuthors(p, 3)} · {p.publication_year ?? "n.d."}{p.venue ? ` · ${p.venue}` : ""} · {p.citation_count === null ? "citations not reported" : `${fmt(p.citation_count)} citations`}
          </p>
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <PublicationStatus paper={p} />
            <AccessIndicator paper={p} />
            {item.note_count > 0 && (
              <span className="inline-flex items-center gap-1 text-xs text-muted-foreground"><MessageSquareText className="size-3.5" />{item.note_count}</span>
            )}
            {item.tags.map((t) => (
              <span key={t} className="inline-flex items-center gap-1 rounded-md bg-accent px-1.5 py-0.5 text-[11px] text-accent-foreground">
                #{t}
                <button aria-label={`Remove tag ${t}`} onClick={() => patch({ tags: item.tags.filter((x) => x !== t) })}><X className="size-3" /></button>
              </span>
            ))}
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (tag.trim()) patch({ tags: [...item.tags, tag.trim()] })
                setTag("")
              }}
              className="inline-flex items-center gap-1 text-xs text-muted-foreground"
            >
              <Tag className="size-3" />
              <input value={tag} onChange={(e) => setTag(e.target.value)} placeholder="add tag" className="w-20 bg-transparent outline-none" />
            </form>
          </div>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-2">
          <Select value={item.status} onValueChange={(v) => patch({ status: v as ReadingStatus })}>
            <SelectTrigger size="sm" className={cn("w-32", STATUS_STYLE[item.status])}><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value="unread">Unread</SelectItem>
              <SelectItem value="reading">Reading</SelectItem>
              <SelectItem value="completed">Completed</SelectItem>
            </SelectContent>
          </Select>
          <Button
            variant="ghost"
            size="sm"
            className="text-muted-foreground"
            onClick={async () => {
              await api.del(`/collections/${collectionId}/papers/${p.id}`)
              toast.success("Removed from collection")
              onChange()
            }}
          >
            Remove
          </Button>
        </div>
      </div>
    </li>
  )
}

export default function CollectionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)
  const router = useRouter()
  const { data, error, mutate } = useSWR<CollectionDetail>(`/collections/${id}`, fetcher)
  const [filter, setFilter] = useState<"all" | ReadingStatus>("all")
  const items = data?.items.filter((i) => filter === "all" || i.status === filter) ?? []

  return (
    <Page>
      {error && <ErrorState error={error} retry={() => mutate()} />}
      {!data && !error && <Skeleton className="h-24 rounded-xl" />}
      {data && (
        <>
          <PageHeader
            eyebrow="Collection"
            title={data.name}
            description={data.description ?? `${data.paper_count} ${data.paper_count === 1 ? "paper" : "papers"}`}
            actions={
              <>
                <Button variant="outline" size="sm" className="gap-1.5" disabled={!data.paper_count} onClick={() => downloadExport("bibtex", { collection_id: id }).catch((e) => toast.error(e.message))}>
                  <Download className="size-4" /> BibTeX
                </Button>
                <Button variant="outline" size="sm" className="gap-1.5" disabled={!data.paper_count} onClick={() => downloadExport("csv", { collection_id: id }).catch((e) => toast.error(e.message))}>
                  <Download className="size-4" /> CSV
                </Button>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild><Button variant="ghost" size="icon" aria-label="More"><MoreHorizontal className="size-4" /></Button></DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem
                      className="text-destructive"
                      onClick={async () => {
                        if (!confirm(`Delete “${data.name}”? Saved papers stay in the index; notes are kept.`)) return
                        await api.del(`/collections/${id}`)
                        router.push("/library")
                      }}
                    >
                      <Trash2 className="size-4" /> Delete collection
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            }
          />
          <div className="mt-5 mb-4 flex gap-1.5">
            {(["all", "unread", "reading", "completed"] as const).map((s) => (
              <button
                key={s}
                onClick={() => setFilter(s)}
                className={cn("rounded-full px-3 py-1 text-sm capitalize", filter === s ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-muted")}
              >
                {s} <span className="ml-1 text-xs opacity-70">{s === "all" ? data.paper_count : data.status_counts[s] ?? 0}</span>
              </button>
            ))}
          </div>
          {data.items.length === 0 ? (
            <EmptyState title="No papers yet" description="Use the Save button on any search result to add it here." action={<Button asChild><Link href="/discover">Discover papers</Link></Button>} />
          ) : items.length === 0 ? (
            <p className="py-10 text-center text-sm text-muted-foreground">No papers with this status.</p>
          ) : (
            <ul className="space-y-3">{items.map((it) => <ItemRow key={it.paper.id} item={it} collectionId={id} onChange={() => mutate()} />)}</ul>
          )}
        </>
      )}
    </Page>
  )
}
