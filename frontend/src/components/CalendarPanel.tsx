import { useEffect, useState } from "react";
import { CalendarDays, CheckCircle2, Clock, Edit3, Send } from "lucide-react";
import { resolveMediaUrl } from "../api";
import type { ContentPlan, PostRecord } from "../types";

interface CalendarPanelProps {
  plan: ContentPlan | null;
  posts: PostRecord[];
  busy: boolean;
  onUpdateSchedule: (postId: string, scheduledAtIso: string) => Promise<void>;
  onApproveSchedule: (postId: string, scheduledAtIso: string) => Promise<void>;
  onBulkApproveSchedule: (campaignId: string, schedules: Record<string, string>) => Promise<void>;
  onPublishNow: (postId: string) => Promise<void>;
  onRunDueScheduler: () => Promise<void>;
  onSelectPost: (post: PostRecord) => void;
}

function toDatetimeLocalValue(raw?: string | null): string {
  if (!raw) return "";
  const normalized =
    raw.endsWith("Z") || /[+-]\d{2}:?\d{2}$/.test(raw) ? raw : `${raw}Z`;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function localValueToIso(val: string): string {
  if (!val) return "";
  const d = new Date(val);
  if (Number.isNaN(d.getTime())) return "";
  return d.toISOString();
}

export function CalendarPanel({
  plan,
  posts,
  busy,
  onUpdateSchedule,
  onApproveSchedule,
  onBulkApproveSchedule,
  onPublishNow,
  onRunDueScheduler,
  onSelectPost,
}: CalendarPanelProps) {
  const items = plan?.items || [];
  const [draftDates, setDraftDates] = useState<Record<string, string>>({});

  useEffect(() => {
    const initial: Record<string, string> = {};
    for (const p of posts) {
      initial[p.id] = toDatetimeLocalValue(p.scheduled_at);
    }
    setDraftDates(initial);
  }, [posts]);

  const sortedPosts = [...posts].sort((a, b) => {
    const da = a.scheduled_at || a.created_at || "";
    const db = b.scheduled_at || b.created_at || "";
    return da.localeCompare(db);
  });

  const scheduledCount = posts.filter((p) => p.status === "scheduled").length;
  const pendingPosts = sortedPosts.filter((p) => p.status === "in_review" || p.status === "approved");
  const bulkCampaignId = pendingPosts[0]?.campaign_id || sortedPosts[0]?.campaign_id || "";

  function collectSchedulesForCampaign(cid: string): Record<string, string> {
    const out: Record<string, string> = {};
    for (const p of sortedPosts) {
      if (p.campaign_id !== cid) continue;
      const localVal = draftDates[p.id] ?? toDatetimeLocalValue(p.scheduled_at);
      const iso = localValueToIso(localVal);
      if (iso) out[p.id] = iso;
    }
    return out;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
            flexWrap: "wrap",
            marginBottom: 16,
          }}
        >
          <div>
            <h2 style={{ margin: 0, display: "flex", alignItems: "center", gap: 8 }}>
              <CalendarDays size={20} />
              Calendrier Editorial &amp; Planificateur Automatique
            </h2>
            <p style={{ margin: "4px 0 0 0", color: "var(--muted)", fontSize: "0.9rem" }}>
              Ajustez les dates, validez ensemble toute la campagne ({scheduledCount} programme(s)) — le
              planificateur publie automatiquement a l&apos;heure prevue.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {pendingPosts.length > 0 && bulkCampaignId && (
              <button
                type="button"
                className="btn btn-success"
                disabled={busy}
                onClick={() =>
                  onBulkApproveSchedule(bulkCampaignId, collectSchedulesForCampaign(bulkCampaignId))
                }
              >
                <CheckCircle2 size={15} />
                Tout valider &amp; programmer ({pendingPosts.length})
              </button>
            )}
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => onRunDueScheduler()}
            >
              <Send size={15} />
              Publier les posts dus maintenant
            </button>
          </div>
        </div>

        {sortedPosts.length === 0 ? (
          <p style={{ color: "var(--muted)", margin: 0 }}>
            Aucune publication planifiee en base pour le moment. Lancez un plan hebdomadaire depuis
            l&apos;onglet <strong>Campagnes &amp; Pipeline</strong>.
          </p>
        ) : (
          <div className="grid-2">
            {sortedPosts.map((p) => {
              const firstMedia = p.media?.[0];
              const isVid =
                firstMedia?.media_type === "video" ||
                Boolean(firstMedia?.file_path?.endsWith(".mp4")) ||
                p.format === "video" ||
                p.format === "reel";
              const mediaUrl = resolveMediaUrl(firstMedia?.file_path || p.media_url);
              const dateVal = draftDates[p.id] ?? toDatetimeLocalValue(p.scheduled_at);
              const isoVal = localValueToIso(dateVal);

              return (
                <div key={p.id} className="kpi-box" style={{ background: "#fff" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 8,
                      flexWrap: "wrap",
                    }}
                  >
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                      <span className={`badge ${p.platform === "instagram" ? "badge-ig" : "badge-fb"}`}>
                        {p.platform.toUpperCase()}
                      </span>
                      <span className="badge badge-ranim">{p.format || "image"}</span>
                    </div>
                    <span
                      className={`badge ${
                        p.status === "published"
                          ? "badge-ok"
                          : p.status === "scheduled"
                          ? "badge-emna"
                          : "badge-warn"
                      }`}
                    >
                      {p.status} · v{p.version}
                    </span>
                  </div>

                  {mediaUrl && (
                    <div style={{ marginTop: 10 }}>
                      {isVid ? (
                        <video
                          controls
                          playsInline
                          src={mediaUrl}
                          style={{
                            width: "100%",
                            maxHeight: 190,
                            borderRadius: 8,
                            background: "#0f172a",
                          }}
                        />
                      ) : (
                        <img
                          src={mediaUrl}
                          alt={p.title}
                          style={{
                            width: "100%",
                            maxHeight: 190,
                            objectFit: "cover",
                            borderRadius: 8,
                            border: "1px solid var(--border)",
                          }}
                        />
                      )}
                    </div>
                  )}

                  <div style={{ marginTop: 10, fontWeight: 700 }}>{p.title || "Sans titre"}</div>
                  <p style={{ margin: "6px 0 10px 0", fontSize: "0.85rem", color: "var(--muted)" }}>
                    {(p.caption || "").slice(0, 140)}
                    {(p.caption || "").length > 140 ? "..." : ""}
                  </p>

                  <div className="field" style={{ marginBottom: 10 }}>
                    <label style={{ fontSize: "0.8rem" }}>Date &amp; heure prevues</label>
                    <input
                      type="datetime-local"
                      value={dateVal}
                      onChange={(e) =>
                        setDraftDates((prev) => ({ ...prev, [p.id]: e.target.value }))
                      }
                    />
                  </div>

                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      disabled={busy || !isoVal}
                      onClick={() => onUpdateSchedule(p.id, isoVal)}
                    >
                      <Clock size={14} />
                      Enregistrer date
                    </button>

                    {p.status !== "published" && p.status !== "rejected" && (
                      <button
                        type="button"
                        className="btn btn-success"
                        disabled={busy || !isoVal}
                        onClick={() => onApproveSchedule(p.id, isoVal)}
                      >
                        <CheckCircle2 size={14} />
                        {p.status === "scheduled" ? "Re-programmer" : "Valider & Programmer"}
                      </button>
                    )}

                    {(p.status === "approved" || p.status === "scheduled") && (
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={busy}
                        onClick={() => onPublishNow(p.id)}
                      >
                        <Send size={14} />
                        Publier maintenant
                      </button>
                    )}

                    <button
                      type="button"
                      className="btn btn-ghost"
                      disabled={busy}
                      onClick={() => onSelectPost(p)}
                    >
                      <Edit3 size={14} />
                      Valider / Editer
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {items.length > 0 && (
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14 }}>
            <div>
              <h3 style={{ margin: 0 }}>Plan editorial suggere (Agent 3 — Strategy)</h3>
              {plan?.campaign_summary && (
                <p style={{ margin: "4px 0 0 0", color: "var(--muted)", fontSize: "0.88rem" }}>
                  {plan.campaign_summary}
                </p>
              )}
            </div>
            {plan?.posting_cadence && <span className="badge badge-ranim">{plan.posting_cadence}</span>}
          </div>
          <div className="grid-2">
            {items.map((item) => (
              <div key={item.slot_index} className="kpi-box" style={{ background: "#fff" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong>
                    #{item.slot_index} · {item.scheduled_date}{" "}
                    {item.recommended_time ? `a ${item.recommended_time}` : ""}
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
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
