"use client"

import { useState } from "react"
import { Loader2, Trash2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Textarea } from "@/components/ui/textarea"
import { api } from "@/lib/api"
import type { Note } from "@/lib/types"

export function Notes({ notes, target, onChange }: { notes: Note[]; target: { paper_id?: string; project_id?: string }; onChange: () => void }) {
  const [draft, setDraft] = useState("")
  const [busy, setBusy] = useState(false)
  return (
    <div>
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          if (!draft.trim()) return
          setBusy(true)
          try {
            await api.post("/notes", { content: draft.trim(), ...target })
            setDraft("")
            onChange()
          } catch (err) {
            toast.error((err as Error).message)
          } finally {
            setBusy(false)
          }
        }}
      >
        <Textarea value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Write a note — key claims, doubts, how it relates to your question…" className="min-h-20" />
        <div className="mt-2 flex justify-end">
          <Button size="sm" type="submit" disabled={busy || !draft.trim()}>{busy && <Loader2 className="size-3.5 animate-spin" />}Add note</Button>
        </div>
      </form>
      <ul className="mt-3 space-y-2">
        {notes.map((n) => (
          <li key={n.id} className="group rounded-lg border bg-background px-3.5 py-2.5">
            <p className="text-sm whitespace-pre-wrap">{n.content}</p>
            <div className="mt-1.5 flex items-center justify-between text-xs text-muted-foreground">
              <span>{new Date(n.created_at).toLocaleString()}</span>
              <button
                aria-label="Delete note"
                className="opacity-0 transition-opacity group-hover:opacity-100 hover:text-destructive"
                onClick={async () => {
                  await api.del(`/notes/${n.id}`)
                  onChange()
                }}
              >
                <Trash2 className="size-3.5" />
              </button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
