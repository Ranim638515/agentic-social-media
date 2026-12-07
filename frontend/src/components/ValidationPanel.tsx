import { useEffect, useState } from "react";
import { CheckCircle2, Edit3, Image as ImageIcon, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import { API_BASE } from "../api";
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
  onAttachMediaUrl: (publicUrl: string) => Promise<void>;
  onDecision: (
    decision: "approve" | "revision" | "reject",
    comment: string,
    rawMetrics?: Record<string, number>
  ) => Promise<void>;
}

export function ValidationPanel({
  post,
  draft,
  visualAsset,
  qualityReport,
  busy,
  onSaveEdit,
  onAttachMediaUrl,
  onDecision,
}: ValidationPanelProps) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [caption, setCaption] = useState("");
  const [cta, setCta] = useState("");
  const [hashtagsText, setHashtagsText] = useState("");
  const [comment, setComment] = useState("");
  const [publicUrlInput, setPublicUrlInput] = useState("");
  const [impressions, setImpressions] = useState("500");
  const [reach, setReach] = useState("400");
  const [likes, setLikes] = useState("35");
  const [saves, setSaves] = useState("12");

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
          Lancez d&apos;abord une campagne depuis l&apos;onglet <strong>Campagnes &amp; Pipeline IA</strong> pour
          generer un post et le soumettre a validation humaine.
        </p>
      </div>
    );
  }

  const platform = post?.platform || draft?.platform || "instagram";
  const status = post?.status || "in_review";
  const version = post?.version || 1;
  const hashtags = post?.hashtags || draft?.hashtags || [];
  const rawMedia = visualAsset?.public_url || visualAsset?.file_path || post?.media_url || "";
  const mediaSrc = rawMedia.startsWith("/media/") ? `${API_BASE}${rawMedia}` : rawMedia;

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
              {draft?.format && <span className="badge badge-ranim">{draft.format}</span>}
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
            <h3 style={{ marginTop: 0 }}>Direction Visuelle (Agent 5 — Emna)</h3>
            {mediaSrc && (
              <div style={{ marginBottom: 14 }}>
                <img
                  src={mediaSrc}
                  alt={visualAsset?.alt_text || title || "Apercu visuel"}
                  style={{
                    width: "100%",
                    maxHeight: 340,
                    objectFit: "contain",
                    borderRadius: 10,
                    border: "1px solid var(--border)",
                    background: "var(--surface-muted)",
                  }}
                />
              </div>
            )}
            {post && (
              <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
                <input
                  style={{
                    flex: 1,
                    padding: "8px 10px",
                    borderRadius: 8,
                    border: "1px solid var(--border)",
                    fontSize: "0.85rem",
                  }}
                  placeholder="URL publique HTTPS d'image (pour publier sur Instagram)"
                  value={publicUrlInput}
                  onChange={(e) => setPublicUrlInput(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-ghost"
                  disabled={busy || !publicUrlInput.trim()}
                  onClick={() => onAttachMediaUrl(publicUrlInput.trim())}
                >
                  <ImageIcon size={15} />
                  Associer
                </button>
              </div>
            )}
            {visualAsset ? (
              <>
                <div style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
                  <span className="badge badge-emna">Ratio {visualAsset.aspect_ratio || "1:1"}</span>
                  {visualAsset.status && <span className="badge badge-ranim">{visualAsset.status}</span>}
                </div>
                {visualAsset.color_palette && visualAsset.color_palette.length > 0 && (
                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
                    {visualAsset.color_palette.map((hex) => (
                      <span key={hex} className="swatch">
                        <span className="swatch-dot" style={{ background: hex }} />
                        {hex}
                      </span>
                    ))}
                  </div>
                )}
                {visualAsset.text_overlay && (
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.9rem" }}>
                    <strong>Texte sur visuel :</strong> {visualAsset.text_overlay}
                  </p>
                )}
                {visualAsset.image_prompt && (
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.86rem", color: "#334155" }}>
                    <strong>Prompt image :</strong> {visualAsset.image_prompt}
                  </p>
                )}
                {visualAsset.carousel_slides && visualAsset.carousel_slides.length > 0 && (
                  <div style={{ fontSize: "0.84rem" }}>
                    <strong>Slides carrousel :</strong>
                    <ul style={{ margin: "6px 0 0 18px", padding: 0 }}>
                      {visualAsset.carousel_slides.map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </>
            ) : (
              <p style={{ color: "var(--muted)", margin: 0 }}>
                Visuel genere lors de l&apos;execution du workflow.
              </p>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Controle Qualite (Agent 7 — Emna)</h3>
            {qualityReport ? (
              <>
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
                  <span style={{ fontSize: "1.5rem", fontWeight: 700 }}>{qualityReport.score}/100</span>
                  <span
                    className={`badge ${
                      qualityReport.decision === "accept" ? "badge-ok" : "badge-warn"
                    }`}
                  >
                    Decision : {qualityReport.decision}
                  </span>
                </div>
                {qualityReport.brand_alignment && (
                  <p style={{ margin: "0 0 8px 0", fontSize: "0.88rem" }}>
                    {qualityReport.brand_alignment}
                  </p>
                )}
                {qualityReport.issues && qualityReport.issues.length > 0 && (
                  <div className="alert alert-error" style={{ marginBottom: 0 }}>
                    <ShieldAlert size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
                    {qualityReport.issues.join(" · ")}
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
            <div className="grid-4">
              <div className="field">
                <label>Impressions (test)</label>
                <input type="number" value={impressions} onChange={(e) => setImpressions(e.target.value)} />
              </div>
              <div className="field">
                <label>Portee (Reach)</label>
                <input type="number" value={reach} onChange={(e) => setReach(e.target.value)} />
              </div>
              <div className="field">
                <label>Likes</label>
                <input type="number" value={likes} onChange={(e) => setLikes(e.target.value)} />
              </div>
              <div className="field">
                <label>Saves</label>
                <input type="number" value={saves} onChange={(e) => setSaves(e.target.value)} />
              </div>
            </div>
          </div>

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 8 }}>
            <button
              type="button"
              className="btn btn-success"
              disabled={busy}
              onClick={() =>
                onDecision("approve", comment, {
                  impressions: Number(impressions) || 0,
                  reach: Number(reach) || 0,
                  likes: Number(likes) || 0,
                  saves: Number(saves) || 0,
                })
              }
            >
              <CheckCircle2 size={16} />
              Approuver &amp; Publier (Agents 8 → 10)
            </button>
            <button
              type="button"
              className="btn btn-warn"
              disabled={busy}
              onClick={() => onDecision("revision", comment)}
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
