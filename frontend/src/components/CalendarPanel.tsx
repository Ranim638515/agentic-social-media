import { CalendarDays } from "lucide-react";
import type { ContentPlan } from "../types";

interface CalendarPanelProps {
  plan: ContentPlan | null;
}

export function CalendarPanel({ plan }: CalendarPanelProps) {
  const items = plan?.items || [];

  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
        <div>
          <h2 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
            <CalendarDays size={20} />
            Calendrier Editorial (Agent 3 — Strategy)
          </h2>
          {plan?.campaign_summary && (
            <p style={{ margin: "4px 0 0 0", color: "var(--muted)", fontSize: "0.9rem" }}>
              {plan.campaign_summary}
            </p>
          )}
        </div>
        {plan?.posting_cadence && <span className="badge badge-ranim">{plan.posting_cadence}</span>}
      </div>

      {items.length === 0 ? (
        <p style={{ color: "var(--muted)" }}>
          Aucun calendrier genere pour le moment. Lancez un workflow pour planifier vos publications.
        </p>
      ) : (
        <div className="grid-2">
          {items.map((item) => (
            <div key={item.slot_index} className="kpi-box" style={{ background: "#fff" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>
                  #{item.slot_index} · {item.scheduled_date} {item.recommended_time ? `a ${item.recommended_time}` : ""}
                </strong>
                <span className={`badge ${item.platform === "instagram" ? "badge-ig" : "badge-fb"}`}>
                  {item.platform} · {item.format}
                </span>
              </div>
              <div style={{ marginTop: 8, fontWeight: 600 }}>{item.topic}</div>
              <div style={{ marginTop: 4, fontSize: "0.85rem", color: "var(--muted)" }}>
                Pilier : {item.pillar} · Objectif : {item.objective}
              </div>
              <p style={{ margin: "8px 0 0 0", fontSize: "0.88rem" }}>{item.angle}</p>
              {item.visual_brief && (
                <p style={{ margin: "6px 0 0 0", fontSize: "0.82rem", color: "var(--emna)" }}>
                  Brief visuel : {item.visual_brief}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
