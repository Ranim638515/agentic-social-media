import { Brain, TrendingUp } from "lucide-react";
import type { AnalyticsReport, LearningRecommendations, PublicationResults } from "../types";

interface AnalyticsPanelProps {
  publication: PublicationResults | null;
  analytics: AnalyticsReport | null;
  recommendations: LearningRecommendations | null;
  memories: string[];
}

export function AnalyticsPanel({
  publication,
  analytics,
  recommendations,
  memories,
}: AnalyticsPanelProps) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <TrendingUp size={20} />
          Publication &amp; Analytics (Agents 8 &amp; 9 — Emna)
        </h2>

        {publication ? (
          <div className="alert alert-success" style={{ marginBottom: 16 }}>
            Statut publication ({publication.platform}) : <strong>{publication.status}</strong>
            {publication.external_post_id ? ` · ID externe : ${publication.external_post_id}` : ""}
          </div>
        ) : (
          <p style={{ color: "var(--muted)" }}>
            Approuvez une publication dans l&apos;onglet <strong>Validation Humaine</strong> pour declencher
            Publishing, Analytics et Learning.
          </p>
        )}

        {analytics && (
          <>
            <div className="grid-4" style={{ marginBottom: 16 }}>
              <div className="kpi-box">
                <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Impressions</div>
                <div className="kpi-value">{analytics.kpis.impressions}</div>
              </div>
              <div className="kpi-box">
                <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Portee (Reach)</div>
                <div className="kpi-value">{analytics.kpis.reach}</div>
              </div>
              <div className="kpi-box">
                <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Taux d&apos;engagement</div>
                <div className="kpi-value">{analytics.kpis.engagement_rate_pct}%</div>
              </div>
              <div className="kpi-box">
                <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Niveau</div>
                <div className="kpi-value" style={{ textTransform: "uppercase" }}>
                  {analytics.performance_tier}
                </div>
              </div>
            </div>

            <p style={{ margin: "0 0 12px 0" }}>{analytics.summary}</p>
            <div className="grid-2">
              <div className="kpi-box">
                <strong>Ce qui a fonctionne</strong>
                <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: "0.88rem" }}>
                  {analytics.what_worked.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
              <div className="kpi-box">
                <strong>Pistes d&apos;amelioration</strong>
                <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: "0.88rem" }}>
                  {analytics.what_to_improve.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          </>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <Brain size={20} />
          Apprentissage &amp; Memoire de Marque (Agent 10 — Learning)
        </h2>

        {recommendations && (
          <div className="grid-2" style={{ marginBottom: 16 }}>
            <div className="kpi-box">
              <strong>Recommandations strategiques</strong>
              <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: "0.88rem" }}>
                {recommendations.next_strategy_adjustments.map((rec, idx) => (
                  <li key={idx}>{rec}</li>
                ))}
              </ul>
            </div>
            <div className="kpi-box">
              <strong>Patterns gagnants</strong>
              <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: "0.88rem" }}>
                {recommendations.winning_patterns.map((pat, idx) => (
                  <li key={idx}>{pat}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        <h4 style={{ margin: "0 0 8px 0" }}>Historique persistant `brand_memories` (Base PostgreSQL)</h4>
        {memories.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0 }}>
            Aucune memoire enregistree pour cette entreprise pour l&apos;instant.
          </p>
        ) : (
          <ul style={{ margin: "0 0 0 18px", padding: 0, fontSize: "0.9rem" }}>
            {memories.map((mem, idx) => (
              <li key={idx} style={{ marginBottom: 4 }}>
                {mem}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
