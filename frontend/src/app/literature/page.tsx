import { Roadmap } from "@/components/layout/roadmap"
export const metadata = { title: "Literature Review" }
export default function Page() {
  return (
    <Roadmap
      eyebrow="Literature Review"
      title="Understand the papers you’ve found"
      phase="Phase 4"
      description="Read open-access papers section by section, extract structured findings, compare papers side by side and ask questions across a collection, with every answer cited."
      items={[
        "PDF ingestion with PyMuPDF, preserving pages, sections and references",
        "Structured analysis: problem, method, datasets, metrics, findings, limitations, each tied to a page or section",
        "Cross-paper comparison tables that never invent results or disagreements",
        "Citation-grounded Q&A over a collection, which says so when the evidence isn’t there",
      ]}
    />
  )
}
