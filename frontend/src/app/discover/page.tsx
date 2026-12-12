import { Suspense } from "react"
import { DiscoverView } from "@/components/discover/discover-view"

export const metadata = { title: "Discover Papers" }

export default function DiscoverPage() {
  return (
    <Suspense>
      <DiscoverView />
    </Suspense>
  )
}
