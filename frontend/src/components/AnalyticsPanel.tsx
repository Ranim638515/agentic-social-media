import { Brain, TrendingUp } from "lucide-react";
import type {
  AnalyticsReport,
  AnalyticsSummary,
  LearningRecommendations,
  PublicationResults,
} from "../types";

interface AnalyticsPanelProps {
  publication: PublicationResults | null;
  analytics: AnalyticsReport | null;
  recommendations: LearningRecommendations | null;
  summary: AnalyticsSummary | null;
}

export function AnalyticsPanel({
  publication,
  analytics,
  recommendations,
  summary,
}: AnalyticsPanelProps) {
  const memories = summary?.memories || [];
  const pubResults = publication?.results || [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <TrendingUp size={20} />
          Publication &amp; Analytics (Agents 8 &amp; 9 — Emna)
        </h2>

        {pubResults.length > 0 ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 16 }}>
            {pubResults.map((res, idx) => (
              <div
                key={idx}
                className={`alert ${res.status === "published" ? "alert-success" : "alert-error"}`}
                style={{ marginBottom: 0 }}
              >
                <strong>{res.platform.toUpperCase()}</strong> : {res.status}
                {res.external_post_id ? ` · ID externe : ${res.external_post_id}` : ""}
                {res.error ? ` · ${res.error}` : ""}
              </div>
            ))}
          </div>
        ) : (
          <p style={{ color: "var(--muted)" }}>
            Approuvez une publication dans l&apos;onglet <strong>Validation Humaine</strong> pour declencher
            Publishing, Analytics et Learning.
          </p>
        )}

        {(analytics || summary) && (
          <div className="grid-4" style={{ marginBottom: 16 }}>
            <div className="kpi-box">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Publications</div>
              <div className="kpi-value">{summary?.published_count ?? pubResults.length}</div>
            </div>
            <div className="kpi-box">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Impressions</div>
              <div className="kpi-value">
                {analytics?.total_impressions ?? summary?.total_impressions ?? 0}
              </div>
            </div>
            <div className="kpi-box">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Portee (Reach)</div>
              <div className="kpi-value">{analytics?.total_reach ?? summary?.total_reach ?? 0}</div>
            </div>
            <div className="kpi-box">
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>Engagement</div>
              <div className="kpi-value">
                {analytics?.average_engagement_rate != null
                  ? `${analytics.average_engagement_rate}%`
                  : summary?.total_engagement ?? 0}
              </div>
            </div>
          </div>
        )}

        {analytics?.platforms && analytics.platforms.length > 0 && (
          <div className="grid-2">
            {analytics.platforms.map((pm, idx) => (
              <div key={idx} className="kpi-box">
                <strong style={{ textTransform: "uppercase" }}>{pm.platform}</strong>
                <div style={{ fontSize: "0.86rem", marginTop: 6, color: "var(--muted)" }}>
                  Impressions : {pm.impressions} · Reach : {pm.reach} · Likes : {pm.likes} ·
                  Commentaires : {pm.comments} · Partages : {pm.shares}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <Brain size={20} />
          Apprentissage &amp; Memoire de Marque (Agent 10 — Learning)
        </h2>

        {recommendations && (
          <div className="grid-2" style={{ marginBottom: 16 }}>
            {recommendations.recommendations && recommendations.recommendations.length > 0 && (
              <div className="kpi-box">
                <strong>Recommandations strategiques</strong>
                <ul style={{ margin: "6px 0 0 18px", padding: 0, fontSize: "0.88rem" }}>
                  {recommendations.recommendations.map((rec, idx) => (
                    <li key={idx}>
                      {rec.insight} — <em>{rec.recommendation}</em>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="kpi-box">
              <strong>Synthèse &amp; Formats gagnants</strong>
              {recommendations.memory_summary && (
                <p style={{ margin: "6px 0", fontSize: "0.88rem" }}>{recommendations.memory_summary}</p>
              )}
              {recommendations.top_performing_formats && (
                <div style={{ fontSize: "0.84rem", color: "var(--muted)" }}>
                  Formats : {recommendations.top_performing_formats.join(", ")}
                </div>
              )}
            </div>
          </div>
        )}

        <h4 style={{ margin: "0 0 8px 0" }}>Historique persistant `brand_memories`</h4>
        {memories.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0 }}>
            Aucune memoire enregistree pour cette entreprise pour l&apos;instant.
          </p>
        ) : (
          <ul style={{ margin: "0 0 0 18px", padding: 0, fontSize: "0.9rem" }}>
            {memories.map((mem) => (
              <li key={mem.id} style={{ marginBottom: 6 }}>
                {mem.content}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
