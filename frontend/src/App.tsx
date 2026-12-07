import { useEffect, useState } from "react";
import { API_BASE, api } from "./api";
import type {
  AgentRun,
  AnalyticsSummary,
  BrandProfile,
  Campaign,
  Post,
  SocialAccount,
  User,
} from "./types";

type Tab = "campaigns" | "hitl" | "brand" | "analytics";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [tab, setTab] = useState<Tab>("campaigns");
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  // Auth form
  const [companyName, setCompanyName] = useState("Atelier Naturel");
  const [fullName, setFullName] = useState("Emna");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Data state
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [posts, setPosts] = useState<Post[]>([]);
  const [selectedPostId, setSelectedPostId] = useState<string>("");
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [brand, setBrand] = useState<BrandProfile | null>(null);
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null);

  // Campaign launch form
  const [campName, setCampName] = useState("Lancement Gamme Ete");
  const [campGoal, setCampGoal] = useState("Promouvoir notre serum bio eclat et engager l'audience");
  const [bizDesc, setBizDesc] = useState(
    "Atelier Naturel fabrique des cosmetiques bio a base d'actifs botaniques pour les 25-45 ans."
  );
  const [platform, setPlatform] = useState<"instagram" | "facebook">("instagram");
  const [postFormat, setPostFormat] = useState<"image" | "carrousel" | "reel" | "video" | "story">("image");
  const [imageProvider, setImageProvider] = useState<
    "local" | "pollinations" | "together" | "fal" | "openai" | "gemini"
  >("pollinations");
  const [demoMode, setDemoMode] = useState(true);
  const [llmProviderLabel, setLlmProviderLabel] = useState("demo");

  // HITL edit & comment
  const [editingPost, setEditingPost] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editCaption, setEditCaption] = useState("");
  const [editCta, setEditCta] = useState("");
  const [hitlComment, setHitlComment] = useState("");

  // Social account connect form
  const [accPlatform, setAccPlatform] = useState<"instagram" | "facebook">("instagram");
  const [accName, setAccName] = useState("@atelier_naturel");
  const [accExternalId, setAccExternalId] = useState("ig_test_001");
  const [accToken, setAccToken] = useState("test_meta_oauth_token");

  const selectedPost = posts.find((p) => p.id === selectedPostId) || posts[0] || null;

  async function refreshAll() {
    try {
      const [cList, pList, accList, aSum, cfg] = await Promise.all([
        api.listCampaigns(),
        api.listPosts(),
        api.listSocialAccounts(),
        api.getAnalyticsSummary(),
        api.getConfigStatus(),
      ]);
      setCampaigns(cList);
      setPosts(pList);
      setAccounts(accList);
      setAnalytics(aSum);
      setLlmProviderLabel(cfg.llm_provider);
      setDemoMode(!cfg.llm_configured);
      if (["local", "pollinations", "together", "fal", "openai", "gemini"].includes(cfg.image_provider)) {
        setImageProvider(cfg.image_provider as "local" | "pollinations" | "together" | "fal" | "openai" | "gemini");
      }
      if (pList.length > 0 && !selectedPostId) {
        setSelectedPostId(pList[0].id);
      }
      try {
        const bp = await api.getBrandProfile();
        setBrand(bp);
      } catch {
        setBrand(null);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur de chargement");
    }
  }

  useEffect(() => {
    const tok = localStorage.getItem("token");
    if (!tok) return;
    api
      .me()
      .then((u) => {
        setUser(u);
        refreshAll();
      })
      .catch(() => localStorage.removeItem("token"));
  }, []);

  async function handleAuth(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res =
        authMode === "register"
          ? await api.register({ company_name: companyName, full_name: fullName, email, password })
          : await api.login(email, password);
      localStorage.setItem("token", res.access_token);
      const u = await api.me();
      setUser(u);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur d'authentification");
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("token");
    setUser(null);
    setPosts([]);
    setCampaigns([]);
  }

  async function handleCreateAndRunCampaign(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const c = await api.createCampaign(campName, campGoal);
      const res = await api.runCampaign(c.id, {
        business_description: bizDesc,
        platform,
        post_format: postFormat,
        image_provider: imageProvider,
        demo_mode: demoMode,
      });
      const rList = await api.listCampaignRuns(c.id);
      setRuns(rList);
      await refreshAll();
      setSelectedPostId(res.post.id);
      setNotice("Workflow execute jusqu'a la validation humaine (HITL) !");
      setTab("hitl");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Echec de lancement du workflow");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecision(decision: "approve" | "edit" | "revision" | "reject") {
    if (!selectedPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      if (decision === "edit") {
        await api.editPost(selectedPost.id, {
          title: editTitle,
          caption: editCaption,
          cta: editCta,
        });
        setEditingPost(false);
        setNotice("Post modifie (nouvelle version creee) : re-approbation requise !");
      } else {
        await api.decidePost(selectedPost.id, {
          decision,
          comment: hitlComment,
          target: "content",
        });
        setHitlComment("");
        setNotice(`Decision '${decision}' enregistree.`);
      }
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur decision HITL");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublish() {
    if (!selectedPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const res = await api.publishPost(selectedPost.id);
      await refreshAll();
      setNotice(
        `Publication terminee ! Reach estime : ${res.analytics_report.total_reach}, Engagement : ${res.analytics_report.average_engagement_rate}%`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Publication bloquee");
    } finally {
      setBusy(false);
    }
  }

  async function handleConnectAccount(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.connectSocialAccount({
        platform: accPlatform,
        account_name: accName,
        external_id: accExternalId,
        access_token: accToken,
      });
      await refreshAll();
      setNotice("Compte Meta connecte (token chiffre en base).");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur connexion Meta");
    } finally {
      setBusy(false);
    }
  }

  if (!user) {
    return (
      <div className="auth-box card">
        <h1 style={{ fontSize: 22, marginBottom: 6 }}>Agentic AI Social Media</h1>
        <p style={{ fontSize: 13, color: "var(--muted)", marginBottom: 18 }}>
          Plateforme SaaS multi-agents avec validation humaine (HITL)
        </p>

        {error && <div className="alert alert-error">{error}</div>}

        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <button
            type="button"
            className={`tab-btn ${authMode === "login" ? "active" : ""}`}
            onClick={() => setAuthMode("login")}
          >
            Connexion
          </button>
          <button
            type="button"
            className={`tab-btn ${authMode === "register" ? "active" : ""}`}
            onClick={() => setAuthMode("register")}
          >
            Creer un compte entreprise
          </button>
        </div>

        <form onSubmit={handleAuth}>
          {authMode === "register" && (
            <>
              <div className="field">
                <label>Nom de l'entreprise (Tenant)</label>
                <input value={companyName} onChange={(e) => setCompanyName(e.target.value)} required />
              </div>
              <div className="field">
                <label>Nom complet</label>
                <input value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </div>
            </>
          )}
          <div className="field">
            <label>Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label>Mot de passe (8 car. min)</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
            />
          </div>
          <button className="btn btn-primary" style={{ width: "100%" }} disabled={busy}>
            {busy ? "Chargement..." : authMode === "login" ? "Se connecter" : "Creer mon espace"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-title">
          <span>🤖</span>
          <span>Agentic AI Social Media</span>
        </div>

        <nav className="nav-tabs">
          <button className={`tab-btn ${tab === "campaigns" ? "active" : ""}`} onClick={() => setTab("campaigns")}>
            Campagnes & Orchestrateur
          </button>
          <button className={`tab-btn ${tab === "hitl" ? "active" : ""}`} onClick={() => setTab("hitl")}>
            Validation Humaine ({posts.filter((p) => p.status === "in_review").length})
          </button>
          <button className={`tab-btn ${tab === "brand" ? "active" : ""}`} onClick={() => setTab("brand")}>
            Marque & Comptes Meta
          </button>
          <button className={`tab-btn ${tab === "analytics" ? "active" : ""}`} onClick={() => setTab("analytics")}>
            Analytics & Memoire
          </button>
        </nav>

        <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 12 }}>
          <span style={{ color: "var(--muted)" }}>
            {user.email} ({user.role})
          </span>
          <button className="btn" onClick={logout}>
            Deconnexion
          </button>
        </div>
      </header>

      <main className="main-content">
        {error && <div className="alert alert-error">{error}</div>}
        {notice && <div className="alert alert-ok">{notice}</div>}

        {tab === "campaigns" && (
          <div className="grid-2">
            <div className="card">
              <h2>Lancer une campagne multi-agents (LangGraph)</h2>
              <form onSubmit={handleCreateAndRunCampaign}>
                <div className="field">
                  <label>Nom de la campagne</label>
                  <input value={campName} onChange={(e) => setCampName(e.target.value)} required />
                </div>
                <div className="field">
                  <label>Objectif marketing</label>
                  <textarea rows={2} value={campGoal} onChange={(e) => setCampGoal(e.target.value)} required />
                </div>
                <div className="field">
                  <label>Description de l'entreprise</label>
                  <textarea rows={3} value={bizDesc} onChange={(e) => setBizDesc(e.target.value)} />
                </div>
                <div className="field">
                  <label>Plateforme cible</label>
                  <select value={platform} onChange={(e) => setPlatform(e.target.value as "instagram" | "facebook")}>
                    <option value="instagram">Instagram</option>
                    <option value="facebook">Facebook</option>
                  </select>
                </div>
                <div className="field">
                  <label>Format du contenu</label>
                  <select
                    value={postFormat}
                    onChange={(e) =>
                      setPostFormat(e.target.value as "image" | "carrousel" | "reel" | "video" | "story")
                    }
                  >
                    <option value="image">Post Image (1:1)</option>
                    <option value="carrousel">Carrousel (4:5)</option>
                    <option value="reel">Video Reel MP4 (9:16)</option>
                    <option value="video">Video MP4 (16:9 / 1:1)</option>
                    <option value="story">Story Video MP4 (9:16)</option>
                  </select>
                </div>
                <div className="field">
                  <label>Style de generation visuelle (Agent 5)</label>
                  <select
                    value={imageProvider}
                    onChange={(e) =>
                      setImageProvider(
                        e.target.value as "local" | "pollinations" | "together" | "fal" | "openai" | "gemini"
                      )
                    }
                  >
                    <option value="pollinations">FLUX.1 IA Sans Cle (Pollinations.ai - Pret a l'emploi)</option>
                    <option value="together">Together AI FLUX.1-schnell-Free (Cle TOGETHER_API_KEY)</option>
                    <option value="fal">fal.ai PRO (FLUX.1.1 Pro + Video IA Wan/Kling - Cle FAL_API_KEY)</option>
                    <option value="local">Design Editorial Pro (Local hors-ligne)</option>
                    <option value="openai">OpenAI DALL-E 3 (Cle IMAGE_API_KEY OpenAI requise)</option>
                    <option value="gemini">Google Imagen 3 (Cle IMAGE_API_KEY Gemini requise)</option>
                  </select>
                </div>
                <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 14 }}>
                  <input type="checkbox" checked={demoMode} onChange={(e) => setDemoMode(e.target.checked)} />
                  <span>
                    Mode Demo{" "}
                    <strong style={{ color: demoMode ? "var(--amber)" : "var(--mint)" }}>
                      ({demoMode ? "simule les LLM" : `LLM reel actif : ${llmProviderLabel}`})
                    </strong>
                  </span>
                </label>
                <button className="btn btn-primary" disabled={busy}>
                  {busy ? "Orchestration en cours..." : "Generer & Soumettre a validation"}
                </button>
              </form>
            </div>

            <div className="card">
              <h2>Journal d'execution des Agents (AgentRuns)</h2>
              {runs.length === 0 ? (
                <p style={{ fontSize: 13, color: "var(--muted)" }}>
                  Lancez une campagne pour observer la trace de chaque agent LangGraph (1 → 7 + pause HITL).
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {runs.map((r) => (
                    <div
                      key={r.id}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        padding: "8px 12px",
                        background: "var(--surface-alt)",
                        borderRadius: 8,
                        fontSize: 12.5,
                      }}
                    >
                      <strong>{r.agent_name}</strong>
                      <span style={{ color: r.status === "success" ? "var(--mint)" : "var(--coral)", fontWeight: 700 }}>
                        {r.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              <h3 style={{ marginTop: 20 }}>Historique des campagnes ({campaigns.length})</h3>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {campaigns.slice(0, 5).map((c) => (
                  <div
                    key={c.id}
                    style={{
                      padding: "8px 12px",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      fontSize: 12.5,
                    }}
                  >
                    <strong>{c.name}</strong> — <span style={{ color: "var(--muted)" }}>{c.status}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "hitl" && (
          <div className="grid-2">
            <div className="card">
              <h2>Publications a valider ({posts.length})</h2>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 16 }}>
                {posts.map((p) => (
                  <button
                    key={p.id}
                    onClick={() => {
                      setSelectedPostId(p.id);
                      setEditingPost(false);
                    }}
                    style={{
                      textAlign: "left",
                      padding: "10px 12px",
                      borderRadius: 10,
                      border: selectedPost?.id === p.id ? "2px solid var(--sky)" : "1px solid var(--border)",
                      background: "var(--surface)",
                      cursor: "pointer",
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 13 }}>{p.title}</div>
                      <div style={{ fontSize: 11.5, color: "var(--muted)" }}>
                        {p.platform.toUpperCase()} • {p.format} • v{p.version}
                      </div>
                    </div>
                    <span className={`pill pill-${p.status}`}>{p.status}</span>
                  </button>
                ))}
              </div>

              {selectedPost && (
                <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}>
                  <h3>Audit Qualite (Agent 7)</h3>
                  <p style={{ fontSize: 13, marginBottom: 8 }}>
                    Score : <strong>{selectedPost.quality_report?.score ?? "N/A"} / 100</strong> • Decision :{" "}
                    <strong>{selectedPost.quality_report?.decision ?? "accept"}</strong>
                  </p>
                  {selectedPost.quality_report?.revision_instructions && (
                    <div className="alert alert-error" style={{ fontSize: 12 }}>
                      {selectedPost.quality_report.revision_instructions}
                    </div>
                  )}

                  <div className="field" style={{ marginTop: 10 }}>
                    <label>Commentaire / Consigne de revision</label>
                    <input
                      value={hitlComment}
                      onChange={(e) => setHitlComment(e.target.value)}
                      placeholder="Ex: Rendre le CTA plus percutant..."
                    />
                  </div>

                  <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
                    <button className="btn btn-mint" disabled={busy} onClick={() => handleDecision("approve")}>
                      ✓ Approuver (v{selectedPost.version})
                    </button>
                    <button
                      className="btn btn-sky"
                      disabled={busy}
                      onClick={() => {
                        setEditTitle(selectedPost.title);
                        setEditCaption(selectedPost.caption);
                        setEditCta(selectedPost.cta);
                        setEditingPost(!editingPost);
                      }}
                    >
                      ✏️ Editer
                    </button>
                    <button className="btn btn-amber" disabled={busy} onClick={() => handleDecision("revision")}>
                      🔄 Demander revision
                    </button>
                    <button className="btn btn-coral" disabled={busy} onClick={() => handleDecision("reject")}>
                      ✕ Rejeter
                    </button>
                  </div>

                  {editingPost && (
                    <div style={{ padding: 12, background: "var(--surface-alt)", borderRadius: 10, marginBottom: 12 }}>
                      <div className="field">
                        <label>Titre</label>
                        <input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                      </div>
                      <div className="field">
                        <label>Legende</label>
                        <textarea rows={3} value={editCaption} onChange={(e) => setEditCaption(e.target.value)} />
                      </div>
                      <div className="field">
                        <label>CTA</label>
                        <input value={editCta} onChange={(e) => setEditCta(e.target.value)} />
                      </div>
                      <button className="btn btn-primary" disabled={busy} onClick={() => handleDecision("edit")}>
                        Enregistrer (invalide l'approbation precedente)
                      </button>
                    </div>
                  )}

                  <button
                    className="btn btn-primary"
                    style={{ width: "100%" }}
                    disabled={busy || selectedPost.status !== "approved"}
                    onClick={handlePublish}
                  >
                    🚀 Publier via Meta API (Agents 8 → 9 → 10)
                  </button>
                </div>
              )}
            </div>

            <div className="card">
              <h2>Apercu Realiste ({selectedPost?.platform || "instagram"})</h2>
              {selectedPost ? (
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
                    <strong>{selectedPost.title}</strong>
                    <span className={`pill pill-${selectedPost.status}`}>v{selectedPost.version}</span>
                  </div>
                  {selectedPost.media[0] &&
                    (selectedPost.media[0].media_type === "video" ? (
                      <video
                        className="post-preview-img"
                        src={`${API_BASE}${selectedPost.media[0].file_path}`}
                        controls
                        autoPlay
                        loop
                        muted
                        playsInline
                      />
                    ) : (
                      <img
                        className="post-preview-img"
                        src={`${API_BASE}${selectedPost.media[0].file_path}`}
                        alt={selectedPost.title}
                      />
                    ))}
                  <p style={{ fontSize: 13.5, marginBottom: 8 }}>{selectedPost.caption}</p>
                  <p style={{ fontSize: 13, fontWeight: 600, color: "var(--sky)", marginBottom: 8 }}>
                    {selectedPost.cta}
                  </p>
                  <p style={{ fontSize: 12, color: "var(--lavender)", fontWeight: 600 }}>
                    {selectedPost.hashtags.join(" ")}
                  </p>

                  {selectedPost.publications.length > 0 && (
                    <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--border)" }}>
                      <h3>Resultats de publication</h3>
                      {selectedPost.publications.map((pub) => (
                        <div key={pub.id} style={{ fontSize: 12 }}>
                          {pub.platform} : <strong>{pub.status}</strong> ({pub.external_post_id || pub.error})
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p style={{ fontSize: 13, color: "var(--muted)" }}>Aucune publication generee pour l'instant.</p>
              )}
            </div>
          </div>
        )}

        {tab === "brand" && (
          <div className="grid-2">
            <div className="card">
              <h2>Profil de Marque (Agent 1)</h2>
              {brand ? (
                <div style={{ fontSize: 13, display: "flex", flexDirection: "column", gap: 8 }}>
                  <div><strong>Secteur :</strong> {brand.sector}</div>
                  <div><strong>Audience :</strong> {brand.audience}</div>
                  <div><strong>Ton :</strong> {brand.tone}</div>
                  <div><strong>Couleurs :</strong> {(brand.visual_identity?.colors || []).join(", ")}</div>
                  <div><strong>Style :</strong> {brand.visual_identity?.style}</div>
                </div>
              ) : (
                <p style={{ fontSize: 13, color: "var(--muted)" }}>
                  Lancez une premiere campagne pour generer automatiquement le profil de marque.
                </p>
              )}
            </div>

            <div className="card">
              <h2>Comptes Meta Connectes (Tokens chiffres)</h2>
              <form onSubmit={handleConnectAccount} style={{ marginBottom: 16 }}>
                <div className="field">
                  <label>Plateforme</label>
                  <select
                    value={accPlatform}
                    onChange={(e) => setAccPlatform(e.target.value as "instagram" | "facebook")}
                  >
                    <option value="instagram">Instagram</option>
                    <option value="facebook">Facebook</option>
                  </select>
                </div>
                <div className="field">
                  <label>Nom du compte</label>
                  <input value={accName} onChange={(e) => setAccName(e.target.value)} required />
                </div>
                <div className="field">
                  <label>ID Externe Meta</label>
                  <input value={accExternalId} onChange={(e) => setAccExternalId(e.target.value)} required />
                </div>
                <div className="field">
                  <label>Token OAuth (chiffre au repos cote serveur)</label>
                  <input type="password" value={accToken} onChange={(e) => setAccToken(e.target.value)} />
                </div>
                <button className="btn btn-primary" disabled={busy}>
                  Connecter le compte
                </button>
              </form>

              {accounts.map((a) => (
                <div
                  key={a.id}
                  style={{
                    padding: "8px 12px",
                    border: "1px solid var(--border)",
                    borderRadius: 8,
                    fontSize: 12.5,
                    marginBottom: 6,
                    display: "flex",
                    justifyContent: "space-between",
                  }}
                >
                  <span>
                    <strong>{a.platform}</strong> — {a.account_name} ({a.external_id})
                  </span>
                  <span style={{ color: "var(--mint)", fontWeight: 700 }}>
                    {a.has_token ? "Token chiffre ✓" : "Sandbox"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "analytics" && (
          <div>
            <div className="grid-3" style={{ marginBottom: 20 }}>
              <div className="card">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>Publications reussies</div>
                <div style={{ fontSize: 28, fontWeight: 800, color: "var(--sky)" }}>
                  {analytics?.published_count ?? 0}
                </div>
              </div>
              <div className="card">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>Portee totale (Reach)</div>
                <div style={{ fontSize: 28, fontWeight: 800, color: "var(--lavender)" }}>
                  {analytics?.total_reach ?? 0}
                </div>
              </div>
              <div className="card">
                <div style={{ fontSize: 12, color: "var(--muted)" }}>Interactions totales</div>
                <div style={{ fontSize: 28, fontWeight: 800, color: "var(--mint)" }}>
                  {analytics?.total_engagement ?? 0}
                </div>
              </div>
            </div>

            <div className="card">
              <h2>Memoire de Marque & Recommandations (Agent 10 - pgvector)</h2>
              {analytics?.memories.length ? (
                analytics.memories.map((m) => (
                  <div
                    key={m.id}
                    style={{
                      padding: 12,
                      background: "var(--surface-alt)",
                      borderRadius: 8,
                      marginBottom: 8,
                      fontSize: 13,
                    }}
                  >
                    <strong>Insight :</strong> {m.content}
                  </div>
                ))
              ) : (
                <p style={{ fontSize: 13, color: "var(--muted)" }}>
                  Publiez un post approuve pour declencher Analytics (Agent 9) et Learning (Agent 10).
                </p>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
