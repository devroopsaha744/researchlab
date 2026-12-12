"use client"

import { useState } from "react"
import useSWR from "swr"
import { Bookmark, BookmarkCheck, Check, Loader2, Plus } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { api, fetcher } from "@/lib/api"
import type { Collection } from "@/lib/types"
import { cn } from "@/lib/utils"

export function SaveToCollection({
  paperId, savedIds = [], onSaved, size = "sm",
}: { paperId: string; savedIds?: string[]; onSaved?: (collectionId: string) => void; size?: "sm" | "default" }) {
  const [open, setOpen] = useState(false)
  const [saved, setSaved] = useState<string[]>(savedIds)
  const [busy, setBusy] = useState<string | null>(null)
  const [name, setName] = useState("")
  const { data: collections, mutate } = useSWR<Collection[]>(open ? "/collections" : null, fetcher)

  async function save(collectionId: string) {
    setBusy(collectionId)
    try {
      await api.post(`/collections/${collectionId}/papers`, { paper_id: paperId })
      setSaved((s) => [...new Set([...s, collectionId])])
      mutate()
      onSaved?.(collectionId)
      toast.success("Saved to collection")
    } catch (e) {
      toast.error((e as Error).message)
    } finally {
      setBusy(null)
    }
  }

  async function createAndSave() {
    if (!name.trim()) return
    setBusy("new")
    try {
      const c = await api.post<Collection>("/collections", { name: name.trim() })
      setName("")
      await mutate()
      await save(c.id)
    } catch (e) {
      toast.error((e as Error).message)
      setBusy(null)
    }
  }

  const isSaved = saved.length > 0
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button variant={isSaved ? "secondary" : "outline"} size={size} className="gap-1.5">
          {isSaved ? <BookmarkCheck className="size-4 text-primary" /> : <Bookmark className="size-4" />}
          {isSaved ? "Saved" : "Save"}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-72 p-2">
        <p className="px-2 pt-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">Save to collection</p>
        <div className="max-h-60 overflow-y-auto">
          {!collections && (
            <div className="flex items-center gap-2 px-2 py-3 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> Loading collections…
            </div>
          )}
          {collections?.length === 0 && <p className="px-2 py-2 text-sm text-muted-foreground">No collections yet. Create one below.</p>}
          {collections?.map((c) => {
            const has = saved.includes(c.id)
            return (
              <button
                key={c.id}
                disabled={has || busy !== null}
                onClick={() => save(c.id)}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent disabled:cursor-default",
                  has && "text-muted-foreground",
                )}
              >
                <span className="flex-1 truncate">{c.name}</span>
                <span className="text-xs text-muted-foreground">{c.paper_count}</span>
                {busy === c.id ? <Loader2 className="size-3.5 animate-spin" /> : has ? <Check className="size-3.5 text-primary" /> : null}
              </button>
            )
          })}
        </div>
        <form
          className="mt-2 flex gap-1.5 border-t pt-2"
          onSubmit={(e) => {
            e.preventDefault()
            createAndSave()
          }}
        >
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="New collection…" className="h-8" />
          <Button type="submit" size="icon" className="size-8 shrink-0" disabled={!name.trim() || busy !== null} aria-label="Create collection">
            {busy === "new" ? <Loader2 className="size-4 animate-spin" /> : <Plus className="size-4" />}
          </Button>
        </form>
      </PopoverContent>
    </Popover>
  )
}
