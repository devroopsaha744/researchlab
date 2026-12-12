// All calls go to same-origin /api/*, which next.config rewrites to the FastAPI backend.
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    })
  } catch {
    throw new ApiError(0, "Could not reach the ResearchLab API. Is the backend running?")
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
