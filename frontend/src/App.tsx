import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  BarChart3,
  CalendarDays,
  CheckSquare,
  Link2,
  LogOut,
  Play,
  Plus,
  Rocket,
  Sparkles,
} from "lucide-react";
import {
  connectSocialAccount,
  createCampaign,
  deleteSocialAccount,
  editPost,
  fetchAnalyticsSummary,
  fetchBrandProfile,
  fetchCampaigns,
  fetchConfigStatus,
  fetchMe,
  fetchPosts,
  fetchSocialAccounts,
  getStoredToken,
  publishPost,
  runCampaignWorkflow,
  setStoredToken,
  submitDecision,
} from "./api";
import { AnalyticsPanel } from "./components/AnalyticsPanel";
import { AuthScreen } from "./components/AuthScreen";
import { CalendarPanel } from "./components/CalendarPanel";
import { PipelineBanner } from "./components/PipelineBanner";
import { SocialAccountsPanel } from "./components/SocialAccountsPanel";
import { ValidationPanel } from "./components/ValidationPanel";
import type {
  AnalyticsReport,
  AnalyticsSummary,
  BrandProfile,
  Campaign,
  ContentPlan,
  LearningRecommendations,
  PostDraft,
  PostRecord,
  PublicationResults,
  QualityReport,
  SocialAccount,
  User,
  VisualAsset,
} from "./types";

type NavTab = "campaigns" | "validation" | "calendar" | "analytics" | "social";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [initializing, setInitializing] = useState(true);
  const [activeTab, setActiveTab] = useState<NavTab>("campaigns");

  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [selectedCampaignId, setSelectedCampaignId] = useState("");
  const [newName, setNewName] = useState("Lancement Gamme Ete");
  const [newGoal, setNewGoal] = useState("Promouvoir notre serum bio eclat et engager l'audience");

  const [businessDesc, setBusinessDesc] = useState(
    "Atelier Naturel fabrique des cosmetiques bio a base d'actifs botaniques pour les 25-45 ans."
  );
  const [platform, setPlatform] = useState<"instagram" | "facebook">("instagram");
  const [postFormat, setPostFormat] = useState<"image" | "carrousel" | "reel" | "video" | "story">("image");
  const [imageProvider, setImageProvider] = useState("pollinations");
  const [demoMode, setDemoMode] = useState(true);
  const [llmLabel, setLlmLabel] = useState("demo");

  const [postsPerWeek, setPostsPerWeek] = useState(3);
  const [weeks, setWeeks] = useState(1);

  const [brandProfile, setBrandProfile] = useState<BrandProfile>({});
  const [contentPlan, setContentPlan] = useState<ContentPlan | null>(null);
  const [posts, setPosts] = useState<PostRecord[]>([]);
  const [currentPost, setCurrentPost] = useState<PostRecord | null>(null);
  const [currentDraft, setCurrentDraft] = useState<PostDraft | null>(null);
  const [visualAsset, setVisualAsset] = useState<VisualAsset | null>(null);
  const [qualityReport, setQualityReport] = useState<QualityReport | null>(null);
  const [publication, setPublication] = useState<PublicationResults | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsReport | null>(null);
  const [recommendations, setRecommendations] = useState<LearningRecommendations | null>(null);
  const [analyticsSummary, setAnalyticsSummary] = useState<AnalyticsSummary | null>(null);
  const [socialAccounts, setSocialAccounts] = useState<SocialAccount[]>([]);

  const [stage, setStage] = useState<
    "idle" | "running_pre" | "awaiting_human" | "running_post" | "completed" | "rejected"
  >("idle");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadWorkspace = useCallback(async () => {
    const me = await fetchMe();
    setUser(me);
    const [campList, postList, accounts, brand, summary, cfg] = await Promise.all([
      fetchCampaigns(),
      fetchPosts(),
      fetchSocialAccounts(),
      fetchBrandProfile(),
      fetchAnalyticsSummary(),
      fetchConfigStatus(),
    ]);
    setCampaigns(campList);
    setPosts(postList);
    setSocialAccounts(accounts);
    if (brand) setBrandProfile(brand);
    setAnalyticsSummary(summary);
    setLlmLabel(cfg.llm_provider);
    setDemoMode(!cfg.llm_configured);
    if (cfg.image_provider) setImageProvider(cfg.image_provider);
    if (campList.length > 0) {
      setSelectedCampaignId((prev) => prev || campList[0].id);
    }
    if (postList.length > 0) {
      setCurrentPost((prev) => prev || postList[0]);
    }
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setInitializing(false);
      return;
    }
    loadWorkspace()
      .catch(() => {
        setStoredToken("");
        setUser(null);
      })
      .finally(() => setInitializing(false));
  }, [loadWorkspace]);

  function logout() {
    setStoredToken("");
    setUser(null);
    setCampaigns([]);
    setCurrentPost(null);
    setCurrentDraft(null);
    setVisualAsset(null);
    setStage("idle");
  }

  async function handleCreateCampaign(e: FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const created = await createCampaign(newName.trim(), newGoal.trim());
      setCampaigns((prev) => [created, ...prev]);
      setSelectedCampaignId(created.id);
      setNotice(`Campagne '${created.name}' creee.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de creer la campagne");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunWorkflow(e: FormEvent) {
    e.preventDefault();
    if (!selectedCampaignId) {
      setError("Creez ou selectionnez d'abord une campagne.");
      return;
    }
    setError("");
    setNotice("");
    setBusy(true);
    setStage("running_pre");
    try {
      const res = await runCampaignWorkflow(selectedCampaignId, {
        business_description: businessDesc,
        platform,
        post_format: postFormat,
        image_provider: imageProvider,
        posts_per_week: Number(postsPerWeek) || 3,
        weeks: Number(weeks) || 1,
        demo_mode: demoMode,
      });
      setCurrentPost(res.post);
      setCurrentDraft({
        platform: res.post.platform,
        format: res.post.format,
        title: res.post.title,
        caption: res.post.caption,
        cta: res.post.cta,
        hashtags: res.post.hashtags,
      });
      setVisualAsset(res.visual_asset);
      setQualityReport(res.post.quality_report || null);
      setContentPlan(res.content_plan);
      setPublication(null);
      setAnalytics(null);
      setRecommendations(null);
      setStage("awaiting_human");
      setNotice("Agents 1 a 7 termines ! Le post attend votre validation humaine.");
      setActiveTab("validation");
      await loadWorkspace();
    } catch (err) {
      setStage("idle");
      setError(err instanceof Error ? err.message : "Erreur pendant l'execution du workflow");
    } finally {
      setBusy(false);
    }
  }

  async function handleSaveEdit(payload: {
    title: string;
    caption: string;
    cta: string;
    hashtags: string[];
  }) {
    if (!currentPost) return;
    setError("");
    setBusy(true);
    try {
      const updated = await editPost(currentPost.id, payload);
      setCurrentPost(updated);
      setNotice(`Post mis a jour (version v${updated.version}). Validation requise avant envoi.`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de l'edition");
    } finally {
      setBusy(false);
    }
  }

  async function handleConnectSocial(payload: {
    platform: "instagram" | "facebook";
    account_name: string;
    external_id: string;
    access_token: string;
  }) {
    setError("");
    setBusy(true);
    try {
      await connectSocialAccount(payload);
      setNotice(`Compte ${payload.platform} connecte.`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur de connexion Meta");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeleteSocial(id: string) {
    setError("");
    setBusy(true);
    try {
      await deleteSocialAccount(id);
      setNotice("Compte Meta supprime.");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la suppression");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecision(
    decision: "approve" | "revision" | "reject",
    comment: string,
    target: "content" | "visual" | "both" = "content"
  ) {
    if (!currentPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    if (decision === "approve") {
      setStage("running_post");
    }
    try {
      const decided = await submitDecision(currentPost.id, { decision, comment, target });
      setCurrentPost(decided);

      if (decision === "approve") {
        const pubRes = await publishPost(decided.id, [decided.platform]);
        setCurrentPost(pubRes.post);
        setPublication(pubRes.publication_results);
        setAnalytics(pubRes.analytics_report);
        setRecommendations(pubRes.recommendations);
        setStage("completed");
        setNotice("Post approuve, publie (Agents 8 → 10) et memoire de marque mise a jour !");
        setActiveTab("analytics");
      } else if (decision === "revision") {
        if (decided.quality_report) setQualityReport(decided.quality_report);
        setVisualAsset(null);
        setStage("awaiting_human");
        setNotice("Nouvelle version generee par l'IA suite a votre demande de revision.");
      } else {
        setStage("rejected");
        setNotice("Post rejete : aucune publication effectuee.");
      }
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la validation");
    } finally {
      setBusy(false);
    }
  }

  if (initializing) {
    return (
      <div className="auth-wrapper">
        <div className="card">Chargement de l&apos;espace de travail...</div>
      </div>
    );
  }

  if (!user) {
    return <AuthScreen onAuthenticated={loadWorkspace} />;
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div className="brand-mark" style={{ width: 34, height: 34 }}>
            <Sparkles size={17} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: "0.95rem" }}>Agentic Social AI</div>
            <div style={{ fontSize: "0.72rem", color: "#94a3b8" }}>Multi-Tenant Studio</div>
          </div>
        </div>

        <nav className="sidebar-nav">
          <button
            type="button"
            className={`nav-item ${activeTab === "campaigns" ? "active" : ""}`}
            onClick={() => setActiveTab("campaigns")}
          >
            <Rocket size={17} />
            Campagnes &amp; Pipeline
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === "validation" ? "active" : ""}`}
            onClick={() => setActiveTab("validation")}
          >
            <CheckSquare size={17} />
            Validation Humaine
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === "calendar" ? "active" : ""}`}
            onClick={() => setActiveTab("calendar")}
          >
            <CalendarDays size={17} />
            Calendrier Editorial
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === "analytics" ? "active" : ""}`}
            onClick={() => setActiveTab("analytics")}
          >
            <BarChart3 size={17} />
            Analytics &amp; Memoire
          </button>
          <button
            type="button"
            className={`nav-item ${activeTab === "social" ? "active" : ""}`}
            onClick={() => setActiveTab("social")}
          >
            <Link2 size={17} />
            Comptes Meta
          </button>
        </nav>

        <div className="sidebar-footer">
          <div style={{ fontWeight: 600 }}>{user.email}</div>
          <div style={{ color: "#94a3b8", marginBottom: 10 }}>Role : {user.role}</div>
          <button
            type="button"
            className="btn btn-ghost"
            style={{ width: "100%", padding: "8px 10px" }}
            onClick={logout}
          >
            <LogOut size={15} />
            Deconnexion
          </button>
        </div>
      </aside>

      <main className="main-area">
        <PipelineBanner stage={stage} />

        {error && <div className="alert alert-error">{error}</div>}
        {notice && <div className="alert alert-success">{notice}</div>}

        {activeTab === "campaigns" && (
          <div className="grid-2">
            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div className="card">
                <h2 style={{ marginTop: 0 }}>1. Creer une campagne</h2>
                <form onSubmit={handleCreateCampaign}>
                  <div className="field">
                    <label>Nom de la campagne</label>
                    <input
                      required
                      minLength={2}
                      placeholder="Ex: Lancement Savon Bio"
                      value={newName}
                      onChange={(e) => setNewName(e.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label>Objectif marketing</label>
                    <input
                      required
                      placeholder="Ex: Augmenter la notoriete sur Instagram"
                      value={newGoal}
                      onChange={(e) => setNewGoal(e.target.value)}
                    />
                  </div>
                  <button type="submit" className="btn btn-ghost" disabled={busy}>
                    <Plus size={16} />
                    Creer la campagne
                  </button>
                </form>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>Profil de marque actif</h3>
                {brandProfile.brand_name || brandProfile.sector ? (
                  <div style={{ fontSize: "0.9rem", display: "flex", flexDirection: "column", gap: 6 }}>
                    <div>
                      <strong>Marque :</strong> {brandProfile.brand_name || "—"} ({brandProfile.sector})
                    </div>
                    <div>
                      <strong>Audience :</strong> {brandProfile.audience || "—"}
                    </div>
                    <div>
                      <strong>Ton :</strong> {brandProfile.tone || "—"}
                    </div>
                  </div>
                ) : (
                  <p style={{ color: "var(--muted)", margin: 0 }}>
                    Sera extrait automatiquement par l&apos;Agent 1 (Business Understanding).
                  </p>
                )}
              </div>
            </div>

            <div className="card">
              <h2 style={{ marginTop: 0 }}>2. Lancer le workflow LangGraph (Agents 1 → 7)</h2>
              <form onSubmit={handleRunWorkflow}>
                <div className="field">
                  <label>Campagne cible</label>
                  <select
                    value={selectedCampaignId}
                    onChange={(e) => setSelectedCampaignId(e.target.value)}
                    required
                  >
                    <option value="">-- Selectionner une campagne --</option>
                    {campaigns.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.status})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label>Description de l&apos;entreprise</label>
                  <textarea
                    rows={3}
                    required
                    minLength={5}
                    value={businessDesc}
                    onChange={(e) => setBusinessDesc(e.target.value)}
                  />
                </div>

                <div className="grid-2">
                  <div className="field">
                    <label>Plateforme cible</label>
                    <select
                      value={platform}
                      onChange={(e) => setPlatform(e.target.value as "instagram" | "facebook")}
                    >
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
                </div>

                <div className="grid-3">
                  <div className="field">
                    <label>Moteur visuel</label>
                    <select value={imageProvider} onChange={(e) => setImageProvider(e.target.value)}>
                      <option value="pollinations">Pollinations FLUX (Gratuit)</option>
                      <option value="local">Studio Editorial Local</option>
                      <option value="together">Together FLUX.1-schnell</option>
                      <option value="fal">fal.ai FLUX Pro / Video (credits requis)</option>
                      <option value="openai">OpenAI Images (credits requis)</option>
                      <option value="gemini">Google Imagen 3 (facturation requise)</option>
                    </select>
                  </div>
                  <div className="field">
                    <label>Posts / semaine</label>
                    <input
                      type="number"
                      min={1}
                      max={14}
                      value={postsPerWeek}
                      onChange={(e) => setPostsPerWeek(Number(e.target.value))}
                    />
                  </div>
                  <div className="field">
                    <label>Semaines</label>
                    <input
                      type="number"
                      min={1}
                      max={8}
                      value={weeks}
                      onChange={(e) => setWeeks(Number(e.target.value))}
                    />
                  </div>
                </div>

                <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.88rem", marginBottom: 14 }}>
                  <input type="checkbox" checked={demoMode} onChange={(e) => setDemoMode(e.target.checked)} />
                  <span>
                    Mode Demo ({demoMode ? "simulateur rapide" : `LLM reel : ${llmLabel}`})
                  </span>
                </label>

                <button type="submit" className="btn btn-primary" disabled={busy || !selectedCampaignId}>
                  <Play size={16} />
                  {busy ? "Execution des 7 agents IA en cours..." : "Generer et soumettre a validation"}
                </button>
              </form>

              {posts.length > 0 && (
                <div style={{ marginTop: 20 }}>
                  <h4 style={{ margin: "0 0 8px 0" }}>Publications en base ({posts.length})</h4>
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {posts.slice(0, 5).map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        className="btn btn-ghost"
                        style={{ justifyContent: "space-between", textAlign: "left" }}
                        onClick={() => {
                          setCurrentPost(p);
                          setCurrentDraft(null);
                          setVisualAsset(null);
                          setQualityReport(p.quality_report || null);
                          setActiveTab("validation");
                        }}
                      >
                        <span>
                          <strong>{p.title || "Sans titre"}</strong> · {p.platform} ({p.format || "image"})
                        </span>
                        <span className="badge badge-human">
                          v{p.version} · {p.status}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "validation" && (
          <ValidationPanel
            post={currentPost}
            draft={currentDraft}
            visualAsset={visualAsset}
            qualityReport={qualityReport}
            busy={busy}
            onSaveEdit={handleSaveEdit}
            onDecision={handleDecision}
          />
        )}

        {activeTab === "calendar" && <CalendarPanel plan={contentPlan} />}

        {activeTab === "analytics" && (
          <AnalyticsPanel
            publication={publication}
            analytics={analytics}
            recommendations={recommendations}
            summary={analyticsSummary}
          />
        )}

        {activeTab === "social" && (
          <SocialAccountsPanel
            accounts={socialAccounts}
            busy={busy}
            onConnect={handleConnectSocial}
            onDelete={handleDeleteSocial}
          />
        )}
      </main>
    </div>
  );
}

export default App;
