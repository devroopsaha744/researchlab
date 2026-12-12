import { Roadmap } from "@/components/layout/roadmap"
export const metadata = { title: "Research Assistant" }
export default function Page() {
  return (
    <Roadmap
      eyebrow="Research Assistant"
      title="Plan research with an AI collaborator"
      phase="Phase 6"
      description="A modular orchestrator (built on Claude) that plans literature work, critiques claims, proposes falsifiable hypotheses and designs experiments. Nothing runs without your approval."
      items={[
        "Research orchestrator with tracked state and provenance",
        "Critical analysis: unsupported claims, weak methods, conflicting findings",
        "Hypothesis generation with supporting and contradicting evidence",
        "Experiment design, plus sandboxed execution only after explicit approval",
        "Reports that never present a proposed experiment as a completed one",
      ]}
    />
  )
}
