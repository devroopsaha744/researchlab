// All calls go to same-origin /api/*, which next.config rewrites to the FastAPI backend.
// Each call carries the signed-in user's short-lived Neon Auth JWT; the backend verifies it.
import { clearApiToken, getApiToken } from "@/lib/auth/client"

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await getApiToken()
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init?.headers || {}),
      },
    })
  } catch {
    throw new ApiError(0, "Could not reach the ResearchLab API. Is the backend running?")
  }
  if (res.status === 401 && typeof window !== "undefined") {
    clearApiToken()
    const back = encodeURIComponent(window.location.pathname + window.location.search)
    // A full reload (not router.push) on purpose: it drops every cached response from the old session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    window.location.assign(`/auth/sign-in?redirectTo=${back}`)
    throw new ApiError(401, "Please sign in")
  }
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail)
    } catch {}
    throw new ApiError(res.status, detail || `Request failed (${res.status})`)
  }
  if (res.status === 204) return undefined as T
  const type = res.headers.get("content-type") || ""
  return (type.includes("application/json") ? res.json() : res.text()) as Promise<T>
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) }),
  patch: <T>(path: string, body?: unknown) => request<T>(path, { method: "PATCH", body: JSON.stringify(body ?? {}) }),
  del: <T>(path: string) => request<T>(path, { method: "DELETE" }),
}

export const fetcher = <T>(path: string) => api.get<T>(path)

export async function downloadExport(kind: "bibtex" | "csv", body: { paper_ids?: string[]; collection_id?: string }) {
  const text = await api.post<string>(`/papers/export/${kind}`, body)
  const blob = new Blob([text], { type: kind === "csv" ? "text/csv" : "application/x-bibtex" })
  const url = URL.createObjectURL(blob)
  const a = document.createElement("a")
  a.href = url
  a.download = kind === "csv" ? "researchlab.csv" : "researchlab.bib"
  a.click()
  URL.revokeObjectURL(url)
}
