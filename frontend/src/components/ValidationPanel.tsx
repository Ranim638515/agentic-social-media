import { useEffect, useState } from "react";
import { CheckCircle2, Edit3, Film, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import { resolveMediaUrl } from "../api";
import type { PostDraft, PostRecord, QualityReport, VisualAsset } from "../types";

interface ValidationPanelProps {
  post: PostRecord | null;
  draft: PostDraft | null;
  visualAsset: VisualAsset | null;
  qualityReport: QualityReport | null;
  busy: boolean;
  onSaveEdit: (payload: {
    title: string;
    caption: string;
    cta: string;
    hashtags: string[];
  }) => Promise<void>;
  onDecision: (
    decision: "approve" | "revision" | "reject",
    comment: string,
    target?: "content" | "visual" | "both"
  ) => Promise<void>;
}

export function ValidationPanel({
  post,
  draft,
  visualAsset,
  qualityReport,
  busy,
  onSaveEdit,
  onDecision,
}: ValidationPanelProps) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [caption, setCaption] = useState("");
  const [cta, setCta] = useState("");
  const [hashtagsText, setHashtagsText] = useState("");
  const [comment, setComment] = useState("");
  const [revisionTarget, setRevisionTarget] = useState<"content" | "visual" | "both">("content");

  useEffect(() => {
    setTitle(post?.title || draft?.title || "");
    setCaption(post?.caption || draft?.caption || "");
    setCta(post?.cta || draft?.cta || "");
    const tags = post?.hashtags || draft?.hashtags || [];
    setHashtagsText(tags.join(" "));
    setEditing(false);
  }, [post?.id, post?.version, draft?.title]);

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

            {visualAsset ? (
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
            ) : (
              !imageSrc &&
              !videoSrc && (
                <p style={{ color: "var(--muted)", margin: 0 }}>
                  Visuel genere lors de l&apos;execution du workflow.
                </p>
              )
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

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 8 }}>
            <button
              type="button"
              className="btn btn-success"
              disabled={busy}
              onClick={() => onDecision("approve", comment)}
            >
              <CheckCircle2 size={16} />
              Approuver &amp; Publier (Agents 8 → 10)
            </button>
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
