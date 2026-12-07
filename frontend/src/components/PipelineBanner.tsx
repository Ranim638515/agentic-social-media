interface PipelineBannerProps {
  stage: "idle" | "running_pre" | "awaiting_human" | "running_post" | "completed" | "rejected";
}

const STEPS = [
  { id: 1, name: "Business", owner: "Ranim", cls: "ranim" },
  { id: 2, name: "Research", owner: "Ranim", cls: "ranim" },
  { id: 3, name: "Strategy", owner: "Ranim", cls: "ranim" },
  { id: 4, name: "Content", owner: "Ranim", cls: "ranim" },
  { id: 5, name: "Visual", owner: "Emna", cls: "emna" },
  { id: 6, name: "SEO", owner: "Ranim", cls: "ranim" },
  { id: 7, name: "Quality", owner: "Emna", cls: "emna" },
  { id: 8, name: "Validation", owner: "Humain", cls: "human" },
  { id: 9, name: "Publishing", owner: "Emna", cls: "emna" },
  { id: 10, name: "Analytics", owner: "Emna", cls: "emna" },
  { id: 11, name: "Learning", owner: "Emna", cls: "emna" },
];

export function PipelineBanner({ stage }: PipelineBannerProps) {
  return (
    <div className="pipeline-strip" aria-label="Architecture LangGraph">
      {STEPS.map((step, idx) => {
        const isDone =
          (stage === "awaiting_human" && idx < 7) ||
          (stage === "running_post" && idx <= 7) ||
          (stage === "completed");
        const isCurrent =
          (stage === "running_pre" && idx < 7) ||
          (stage === "awaiting_human" && idx === 7) ||
          (stage === "running_post" && idx > 7);

        return (
          <div
            key={step.id}
            className={`agent-chip ${step.cls} ${isDone ? "done" : ""} ${isCurrent ? "current" : ""}`}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <strong>{step.name}</strong>
              <span style={{ color: "var(--muted)", fontSize: "0.7rem" }}>{step.owner}</span>
            </div>
            <div style={{ marginTop: 4, color: "var(--muted)", fontSize: "0.72rem" }}>
              {isDone ? "Termine" : isCurrent ? "Actif" : "En attente"}
            </div>
          </div>
        );
      })}
    </div>
  );
}
