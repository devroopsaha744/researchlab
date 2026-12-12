import { Roadmap } from "@/components/layout/roadmap"
export const metadata = { title: "Research Gap Explorer" }
export default function Page() {
  return (
    <Roadmap
      eyebrow="Research Gap Explorer"
      title="See where the open questions are"
      phase="Phase 5"
      description="A knowledge graph linking papers, methods, datasets, findings and limitations, so gaps show up as candidate observations backed by evidence."
      items={[
        "Knowledge graph of questions, methods, datasets, models, findings and limitations",
        "Candidate gaps with supporting and contradicting papers",
        "Suggested searches to validate or rule out each gap",
        "Interactive exploration of related concepts",
      ]}
    />
  )
}
