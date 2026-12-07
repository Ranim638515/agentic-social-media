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
  attachPostMediaUrl,
  connectSocialAccount,
  createCampaign,
  deleteSocialAccount,
  editPost,
  fetchCampaigns,
  fetchMe,
  fetchOverview,
  fetchSocialAccounts,
  getStoredToken,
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
  const [newName, setNewName] = useState("");
  const [newGoal, setNewGoal] = useState("");

  const [businessDesc, setBusinessDesc] = useState(
    "Olive & Co fabrique des savons artisanaux a l'huile d'olive bio a Tunis pour les peaux sensibles."
  );
  const [startDate, setStartDate] = useState("2026-12-07");
  const [postsPerWeek, setPostsPerWeek] = useState(1);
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
  const [memories, setMemories] = useState<string[]>([]);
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
    const [campList, overview, accounts] = await Promise.all([
      fetchCampaigns(),
      fetchOverview(),
      fetchSocialAccounts(),
    ]);
    setCampaigns(campList);
    setSocialAccounts(accounts);
    if (campList.length > 0) {
      setSelectedCampaignId((prev) => prev || campList[0].id);
    }
    setBrandProfile(overview.brand_profile || {});
    setContentPlan(overview.content_plan?.items?.length ? overview.content_plan : null);
    setPosts(overview.posts || []);
    setMemories(overview.brand_memories || []);
    if (overview.posts?.length > 0 && !currentPost) {
      setCurrentPost(overview.posts[0]);
    }
  }, [currentPost]);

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
      setNewName("");
      setNewGoal("");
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
        start_date: startDate,
        posts_per_week: Number(postsPerWeek) || 1,
        weeks: Number(weeks) || 1,
      });
      setCurrentDraft(res.post_draft);
      setVisualAsset(res.visual_asset);
      setQualityReport(res.quality_report);
      setContentPlan(res.content_plan);
      setCurrentPost({
        id: res.post_id,
        campaign_id: res.campaign_id,
        platform: res.post_draft.platform,
        title: res.post_draft.title,
        caption: res.post_draft.caption,
        cta: res.post_draft.cta,
        hashtags: res.post_draft.hashtags,
        status: res.status,
        version: res.post_version,
      });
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
      setCurrentPost({
        ...currentPost,
        ...payload,
        version: updated.version,
        status: updated.status,
      });
      setNotice(`Post mis a jour (version v${updated.version}). Validation requise avant envoi.`);
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de l'edition");
    } finally {
      setBusy(false);
    }
  }

  async function handleAttachMediaUrl(publicUrl: string) {
    if (!currentPost) return;
    setError("");
    setBusy(true);
    try {
      const res = await attachPostMediaUrl(currentPost.id, publicUrl);
      setCurrentPost({ ...currentPost, media_url: res.media_url });
      if (visualAsset) {
        setVisualAsset({ ...visualAsset, public_url: res.media_url });
      }
      setNotice("URL d'image associee au post.");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "URL invalide");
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
    rawMetrics?: Record<string, number>
  ) {
    if (!currentPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    if (decision === "approve") {
      setStage("running_post");
    }
    try {
      const res = await submitDecision(currentPost.id, {
        decision,
        comment,
        raw_metrics: rawMetrics,
      });
      if (decision === "approve") {
        setPublication(res.publication_results || null);
        setAnalytics(res.analytics_report || null);
        setRecommendations(res.recommendations || null);
        setStage("completed");
        setNotice("Post approuve, publie (Agents 8..10) et memoire de marque mise a jour !");
        setActiveTab("analytics");
      } else if (decision === "revision") {
        if (res.post_draft) setCurrentDraft(res.post_draft);
        if (res.quality_report) setQualityReport(res.quality_report);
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
                    rows={4}
                    required
                    minLength={5}
                    value={businessDesc}
                    onChange={(e) => setBusinessDesc(e.target.value)}
                  />
                </div>

                <div className="grid-3">
                  <div className="field">
                    <label>Date de debut</label>
                    <input
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                    />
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

                <button type="submit" className="btn btn-primary" disabled={busy || !selectedCampaignId}>
                  <Play size={16} />
                  {busy ? "Execution des 7 agents IA en cours..." : "Generer et soumettre a validation"}
                </button>
              </form>

              {posts.length > 0 && (
                <div style={{ marginTop: 20 }}>
                  <h4 style={{ margin: "0 0 8px 0" }}>Publications en base ({posts.length})</h4>
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {posts.slice(0, 4).map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        className="btn btn-ghost"
                        style={{ justifyContent: "space-between", textAlign: "left" }}
                        onClick={() => {
                          setCurrentPost(p);
                          setActiveTab("validation");
                        }}
                      >
                        <span>
                          <strong>{p.title || "Sans titre"}</strong> · {p.platform}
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
            onAttachMediaUrl={handleAttachMediaUrl}
            onDecision={handleDecision}
          />
        )}

        {activeTab === "calendar" && <CalendarPanel plan={contentPlan} />}

        {activeTab === "analytics" && (
          <AnalyticsPanel
            publication={publication}
            analytics={analytics}
            recommendations={recommendations}
            memories={memories}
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
