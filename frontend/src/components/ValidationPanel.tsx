import { useEffect, useState } from "react";
import { CalendarDays, CheckCircle2, Edit3, Film, RefreshCw, ShieldAlert, Upload, XCircle } from "lucide-react";
import { resolveMediaUrl } from "../api";
import type { PostDraft, PostRecord, QualityReport, VisualAsset } from "../types";

interface ValidationPanelProps {
  post: PostRecord | null;
  campaignPosts?: PostRecord[];
  draft: PostDraft | null;
  visualAsset: VisualAsset | null;
  qualityReport: QualityReport | null;
  busy: boolean;
  onSelectPost?: (post: PostRecord) => void;
  onBulkApproveSchedule?: (campaignId: string) => Promise<void>;
  onUploadMedia?: (file: File) => Promise<void>;
  onSaveEdit: (payload: {
    title: string;
    caption: string;
    cta: string;
    hashtags: string[];
  }) => Promise<void>;
  onDecision: (
    decision: "approve" | "revision" | "reject",
    comment: string,
    target?: "content" | "visual" | "both",
    targetPlatforms?: Array<"facebook" | "instagram">
  ) => Promise<void>;
  onSchedulePost?: (scheduledAtIso: string, comment: string) => Promise<void>;
}

function toLocalInputValue(raw?: string | null): string {
  const src = raw || new Date(Date.now() + 3600_000).toISOString();
  const normalized =
    src.endsWith("Z") || /[+-]\d{2}:?\d{2}$/.test(src) ? src : `${src}Z`;
  const d = new Date(normalized);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function ValidationPanel({
  post,
  campaignPosts = [],
  draft,
  visualAsset,
  qualityReport,
  busy,
  onSelectPost,
  onBulkApproveSchedule,
  onUploadMedia,
  onSaveEdit,
  onDecision,
  onSchedulePost,
}: ValidationPanelProps) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [caption, setCaption] = useState("");
  const [cta, setCta] = useState("");
  const [hashtagsText, setHashtagsText] = useState("");
  const [comment, setComment] = useState("");
  const [revisionTarget, setRevisionTarget] = useState<"content" | "visual" | "both">("content");
  const [scheduleInput, setScheduleInput] = useState("");
  const [pubFacebook, setPubFacebook] = useState(true);
  const [pubInstagram, setPubInstagram] = useState(false);

  useEffect(() => {
    setTitle(post?.title || draft?.title || "");
    setCaption(post?.caption || draft?.caption || "");
    setCta(post?.cta || draft?.cta || "");
    const tags = post?.hashtags || draft?.hashtags || [];
    setHashtagsText(tags.join(" "));
    setScheduleInput(toLocalInputValue(post?.scheduled_at));
    const plat = post?.platform || draft?.platform || "facebook";
    setPubFacebook(plat === "facebook");
    setPubInstagram(plat === "instagram");
    setEditing(false);
  }, [post?.id, post?.version, post?.scheduled_at, post?.platform, draft?.title]);

  if (!post && !draft) {
    return (
      <div className="card">
        <h2 style={{ marginTop: 0 }}>Validation humaine (Human-in-the-Loop)</h2>
        <p style={{ color: "var(--muted)" }}>
          Lancez d&apos;abord une campagne depuis l&apos;onglet <strong>Campagnes &amp; Pipeline</strong> pour
          generer un post et le soumettre a validation humaine.
        </p>
      </div>
    );
  }

  const platform = post?.platform || draft?.platform || "instagram";
  const format = post?.format || draft?.format || visualAsset?.format || "image";
  const status = post?.status || "in_review";
  const version = post?.version || 1;
  const hashtags = post?.hashtags || draft?.hashtags || [];
  const activeQuality = post?.quality_report || qualityReport;

  const firstDbMedia = post?.media?.[0];
  const rawVideoUrl =
    visualAsset?.video_url ||
    (firstDbMedia?.media_type === "video" || firstDbMedia?.file_path?.endsWith(".mp4")
      ? firstDbMedia.file_path
      : "");
  const rawImageUrl =
    visualAsset?.image_url ||
    visualAsset?.public_url ||
    (firstDbMedia && !firstDbMedia.file_path.endsWith(".mp4") ? firstDbMedia.file_path : "") ||
    post?.media_url ||
    "";

  const videoSrc = resolveMediaUrl(rawVideoUrl);
  const imageSrc = resolveMediaUrl(rawImageUrl);
  const isVideo = Boolean(videoSrc);

  const palette = visualAsset?.colors_used || visualAsset?.color_palette || [];
  const promptPreview = visualAsset?.prompt_used || visualAsset?.image_prompt || "";

  async function handleSave() {
    const parsedTags = hashtagsText
      .split(/[\s,]+/)
      .map((t) => t.trim())
      .filter(Boolean)
      .map((t) => (t.startsWith("#") ? t : `#${t}`));
    await onSaveEdit({ title, caption, cta, hashtags: parsedTags });
    setEditing(false);
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {campaignPosts.length > 1 && post && onSelectPost && (
        <div className="card" style={{ padding: "14px 18px" }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 10,
              flexWrap: "wrap",
              marginBottom: 10,
            }}
          >
            <strong>Posts de la campagne generes ensemble ({campaignPosts.length})</strong>
            {onBulkApproveSchedule &&
              campaignPosts.some((p) => p.status === "in_review" || p.status === "approved") && (
                <button
                  type="button"
                  className="btn btn-success"
                  disabled={busy}
                  onClick={() => onBulkApproveSchedule(post.campaign_id)}
                >
                  <CheckCircle2 size={15} />
                  Tout valider &amp; programmer dans le calendrier
                </button>
              )}
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {campaignPosts.map((cp, idx) => (
              <button
                key={cp.id}
                type="button"
                className={`btn ${cp.id === post.id ? "btn-primary" : "btn-ghost"}`}
                onClick={() => onSelectPost(cp)}
              >
                <span>
                  #{idx + 1} · {cp.platform} ({cp.format || "image"})
                  {cp.scheduled_at ? ` · ${cp.scheduled_at.slice(0, 10)}` : ""}
                </span>
                <span className="badge badge-human" style={{ marginLeft: 4 }}>
                  {cp.status}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="grid-2">
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
            <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
              <span className={`badge ${platform === "instagram" ? "badge-ig" : "badge-fb"}`}>
                {platform.toUpperCase()}
              </span>
              {format && <span className="badge badge-ranim">{format}</span>}
              <span className="badge badge-human">Version v{version}</span>
              <span className={`badge ${status === "published" ? "badge-ok" : "badge-warn"}`}>
                {status}
              </span>
            </div>
            {post && (
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setEditing((v) => !v)}
                disabled={busy}
              >
                <Edit3 size={15} />
                {editing ? "Annuler" : "Editer"}
              </button>
            )}
          </div>

          {editing ? (
            <div style={{ marginTop: 16 }}>
              <div className="alert alert-info">
                Regle de securite : toute modification incremente <code>version</code> et invalide une
                eventuelle approbation precedente.
              </div>
              <div className="field">
                <label>Titre</label>
                <input value={title} onChange={(e) => setTitle(e.target.value)} />
              </div>
              <div className="field">
                <label>Legende (Caption)</label>
                <textarea rows={5} value={caption} onChange={(e) => setCaption(e.target.value)} />
              </div>
              <div className="field">
                <label>Appel a l&apos;action (CTA)</label>
                <input value={cta} onChange={(e) => setCta(e.target.value)} />
              </div>
              <div className="field">
                <label>Hashtags (separes par des espaces)</label>
                <input value={hashtagsText} onChange={(e) => setHashtagsText(e.target.value)} />
              </div>
              <button type="button" className="btn btn-primary" onClick={handleSave} disabled={busy}>
                Enregistrer la version v{version + 1}
              </button>
            </div>
          ) : (
            <div style={{ marginTop: 16 }}>
              <h3 style={{ margin: "0 0 8px 0" }}>{post?.title || draft?.title}</h3>
              {draft?.hook && (
                <p style={{ margin: "0 0 10px 0", fontStyle: "italic", color: "var(--primary)" }}>
                  Hook : &laquo; {draft.hook} &raquo;
                </p>
              )}
              <p style={{ whiteSpace: "pre-wrap", margin: "0 0 12px 0" }}>
                {post?.caption || draft?.caption}
              </p>
              <div
                style={{
                  background: "var(--surface-muted)",
                  padding: "10px 12px",
                  borderRadius: 8,
                  marginBottom: 12,
                  fontSize: "0.9rem",
                }}
              >
                <strong>CTA :</strong> {post?.cta || draft?.cta}
              </div>
              <div className="hashtag-list">
                {hashtags.map((tag) => (
                  <span key={tag} className="hashtag">
                    {tag}
                  </span>
                ))}
              </div>
              {draft?.seo_notes && draft.seo_notes.length > 0 && (
                <div style={{ marginTop: 14, fontSize: "0.82rem", color: "var(--muted)" }}>
                  <strong>Notes SEO (Agent 6) :</strong> {draft.seo_notes.join(" · ")}
                </div>
              )}
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <div className="card">
            <h3 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
              {isVideo && <Film size={18} />}
              Direction Visuelle (Agent 5 — Emna)
            </h3>

            {isVideo ? (
              <div style={{ marginBottom: 14 }}>
                <video
                  key={videoSrc}
                  controls
                  playsInline
                  poster={imageSrc || undefined}
                  src={videoSrc}
                  style={{
                    width: "100%",
                    maxHeight: 420,
                    borderRadius: 10,
                    border: "1px solid var(--border)",
                    background: "#0f172a",
                  }}
                />
              </div>
            ) : (
              imageSrc && (
                <div style={{ marginBottom: 14 }}>
                  <img
                    src={imageSrc}
                    alt={visualAsset?.alt_text || title || "Apercu visuel"}
                    style={{
                      width: "100%",
                      maxHeight: 380,
                      objectFit: "contain",
                      borderRadius: 10,
                      border: "1px solid var(--border)",
                      background: "var(--surface-muted)",
                    }}
                  />
                </div>
              )
            )}

            {visualAsset && (
              <>
                <div style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
                  <span className="badge badge-emna">Ratio {visualAsset.aspect_ratio || "1:1"}</span>
                  {visualAsset.provider && <span className="badge badge-ranim">{visualAsset.provider}</span>}
                  {visualAsset.duration_seconds ? (
                    <span className="badge badge-human">{visualAsset.duration_seconds}s MP4</span>
                  ) : null}
                  {visualAsset.status && <span className="badge badge-ok">{visualAsset.status}</span>}
                </div>
                {palette.length > 0 && (
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
                    {palette.map((hex) => (
                      <span key={hex} className="swatch">
                        <span className="swatch-dot" style={{ background: hex }} />
                        {hex}
                      </span>
                    ))}
                  </div>
                )}
                {promptPreview && (
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.84rem", color: "#334155" }}>
                    <strong>Prompt IA :</strong> {promptPreview}
                  </p>
                )}
              </>
            )}
            {!imageSrc && !videoSrc && !visualAsset && (
              <p style={{ color: "var(--muted)", margin: "0 0 10px 0" }}>
                Visuel genere lors de l&apos;execution du workflow.
              </p>
            )}

            {post && onUploadMedia && (
              <div style={{ marginTop: 10 }}>
                <label
                  className="btn btn-ghost"
                  style={{ display: "inline-flex", alignItems: "center", gap: 6, cursor: "pointer" }}
                >
                  <Upload size={15} />
                  Importer ma video MP4 / image (Facebook &amp; Instagram)
                  <input
                    type="file"
                    accept="video/mp4,video/quicktime,video/webm,image/*"
                    style={{ display: "none" }}
                    disabled={busy}
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) void onUploadMedia(f);
                      e.target.value = "";
                    }}
                  />
                </label>
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Controle Qualite (Agent 7 — Emna)</h3>
            {activeQuality && typeof activeQuality.score === "number" ? (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10, flexWrap: "wrap" }}>
                  <span style={{ fontSize: "1.5rem", fontWeight: 700 }}>{activeQuality.score}/100</span>
                  <span
                    className={`badge ${
                      activeQuality.decision === "accept" ? "badge-ok" : "badge-warn"
                    }`}
                  >
                    Decision : {activeQuality.decision}
                  </span>
                  {typeof activeQuality.brand_alignment === "number" && (
                    <span className="badge badge-ranim">Marque : {activeQuality.brand_alignment}%</span>
                  )}
                  {typeof activeQuality.visual_coherence === "number" && (
                    <span className="badge badge-emna">Visuel : {activeQuality.visual_coherence}%</span>
                  )}
                </div>
                {typeof activeQuality.brand_alignment === "string" && (
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.88rem" }}>
                    {activeQuality.brand_alignment}
                  </p>
                )}
                {activeQuality.issues && activeQuality.issues.length > 0 && (
                  <div className="alert alert-error" style={{ marginBottom: 0 }}>
                    <ShieldAlert size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
                    {activeQuality.issues
                      .map((item) => (typeof item === "string" ? item : item.message))
                      .join(" · ")}
                  </div>
                )}
              </>
            ) : (
              <p style={{ color: "var(--muted)", margin: 0 }}>
                Score et conformite verifies avant validation humaine.
              </p>
            )}
          </div>
        </div>
      </div>

      {post && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Decision Humaine Obligatoire</h3>
          <div className="grid-2">
            <div className="field">
              <label>Commentaire de validation / revision</label>
              <input
                placeholder="Ex: Pret pour publication, ou preciser ce qu'il faut reviser"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>
            <div className="field">
              <label>Cible en cas de revision IA</label>
              <select
                value={revisionTarget}
                onChange={(e) => setRevisionTarget(e.target.value as "content" | "visual" | "both")}
              >
                <option value="content">Contenu (texte, titre, CTA)</option>
                <option value="visual">Visuel (image / video)</option>
                <option value="both">Contenu et Visuel</option>
              </select>
            </div>
          </div>

          <div className="field" style={{ marginTop: 6 }}>
            <label>Date de publication souhaitee dans le calendrier</label>
            <input
              type="datetime-local"
              value={scheduleInput}
              onChange={(e) => setScheduleInput(e.target.value)}
            />
          </div>

          <div style={{ display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap", margin: "10px 0" }}>
            <strong style={{ fontSize: "0.88rem" }}>Publier sur :</strong>
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.88rem" }}>
              <input
                type="checkbox"
                checked={pubFacebook}
                onChange={(e) => setPubFacebook(e.target.checked)}
              />
              Facebook (image, texte &amp; video MP4)
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.88rem" }}>
              <input
                type="checkbox"
                checked={pubInstagram}
                onChange={(e) => setPubInstagram(e.target.checked)}
              />
              Instagram
            </label>
          </div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 8 }}>
            <button
              type="button"
              className="btn btn-success"
              disabled={busy || (!pubFacebook && !pubInstagram)}
              onClick={() => {
                const targets: Array<"facebook" | "instagram"> = [];
                if (pubFacebook) targets.push("facebook");
                if (pubInstagram) targets.push("instagram");
                void onDecision("approve", comment, undefined, targets);
              }}
            >
              <CheckCircle2 size={16} />
              Approuver &amp; Publier maintenant (Agents 8 → 10)
            </button>
            {onSchedulePost && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={busy || !scheduleInput}
                onClick={() => {
                  const iso = new Date(scheduleInput).toISOString();
                  onSchedulePost(iso, comment);
                }}
              >
                <CalendarDays size={16} />
                Approuver &amp; Programmer dans le calendrier
              </button>
            )}
            <button
              type="button"
              className="btn btn-warn"
              disabled={busy}
              onClick={() => onDecision("revision", comment, revisionTarget)}
            >
              <RefreshCw size={16} />
              Demander une revision IA
            </button>
            <button
              type="button"
              className="btn btn-danger"
              disabled={busy}
              onClick={() => onDecision("reject", comment)}
            >
              <XCircle size={16} />
              Rejeter le post
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
