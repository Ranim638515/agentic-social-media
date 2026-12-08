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
  bulkApproveAndSchedule,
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
  runDueScheduler,
  setStoredToken,
  submitDecision,
  uploadPostMedia,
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
  const [newName, setNewName] = useState("Lancement Serum Botanique Eclat");
  const [newGoal, setNewGoal] = useState(
    "Faire decouvrir notre Serum Vitamine C & Figuier de Barbarie bio et generer des commandes en ligne"
  );

  const [businessDesc, setBusinessDesc] = useState(
    "Atelier Naturel (secteur : cosmetiques bio & clean beauty artisanale) formule en petits lots des soins visage vegan a base d'huile de figuier de Barbarie, d'aloe vera frais et d'extraits botaniques presses a froid. Produits phares : Serum Eclat 30ml (65 TND), Creme Hydratante Olive & Neroli (52 TND) et Huile Demaquillante Douce (44 TND). Cible : femmes et hommes de 25-45 ans attentifs a la composition naturelle, sans parabenes ni silicones, avec livraison 48h. Ton : chaleureux, transparent, expert et inspirant en francais. Identite visuelle : palette vert sauge #2D6A4F, beige travertin #F4EFE6 et vert doux #D8F3DC, style editorial lumineux minimaliste. Regles strictes : aucune promesse medicale ni guerison miracle."
  );
  const [platformScope, setPlatformScope] = useState<"facebook" | "instagram" | "both">("facebook");
  const [postFormat, setPostFormat] = useState<"image" | "carrousel" | "reel" | "video" | "story">("image");
  const [imageProvider, setImageProvider] = useState("pollinations");
  const [demoMode, setDemoMode] = useState(true);
  const [llmLabel, setLlmLabel] = useState("demo");
  const [metaMockMode, setMetaMockMode] = useState(false);

  const [postsPerWeek, setPostsPerWeek] = useState(3);
  const [weeks, setWeeks] = useState(1);
  const [planMode, setPlanMode] = useState<"weekly" | "single">("weekly");
  const [startDate, setStartDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [imageCount, setImageCount] = useState(2);
  const [videoCount, setVideoCount] = useState(1);
  const [carouselCount, setCarouselCount] = useState(0);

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
    setMetaMockMode(Boolean(cfg.meta_mock_mode));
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
    const isWeekly = planMode === "weekly";
    const totalWeekly = Math.max(0, imageCount) + Math.max(0, videoCount) + Math.max(0, carouselCount);
    if (isWeekly && totalWeekly === 0) {
      setError("Choisissez au moins 1 publication (image, video ou carrousel) pour la semaine.");
      return;
    }

    setError("");
    setNotice("");
    setBusy(true);
    setStage("running_pre");
    try {
      let targetCampaignId = selectedCampaignId;
      if (!targetCampaignId) {
        const created = await createCampaign(
          newName.trim() || "Nouvelle Campagne",
          newGoal.trim() || businessDesc.slice(0, 120)
        );
        setCampaigns((prev) => [created, ...prev]);
        setSelectedCampaignId(created.id);
        targetCampaignId = created.id;
      }

      const primaryPlat: "facebook" | "instagram" =
        platformScope === "instagram" ? "instagram" : "facebook";
      const platformsList: Array<"facebook" | "instagram"> =
        platformScope === "both" ? ["facebook", "instagram"] : [primaryPlat];

      const res = await runCampaignWorkflow(targetCampaignId, {
        business_description: businessDesc,
        platform: primaryPlat,
        platforms: platformsList,
        post_format: postFormat,
        image_provider: imageProvider,
        posts_per_week: isWeekly ? totalWeekly : Number(postsPerWeek) || 3,
        weeks: Number(weeks) || 1,
        start_date: startDate,
        image_count: isWeekly ? Math.max(0, imageCount) : 0,
        carousel_count: isWeekly ? Math.max(0, carouselCount) : 0,
        video_count: isWeekly ? Math.max(0, videoCount) : 0,
        demo_mode: demoMode,
      });
      const generatedPosts = res.posts && res.posts.length > 0 ? res.posts : [res.post];
      setCurrentPost(generatedPosts[0]);
      setCurrentDraft({
        platform: generatedPosts[0].platform,
        format: generatedPosts[0].format,
        title: generatedPosts[0].title,
        caption: generatedPosts[0].caption,
        cta: generatedPosts[0].cta,
        hashtags: generatedPosts[0].hashtags,
      });
      setVisualAsset(res.visual_asset);
      setQualityReport(generatedPosts[0].quality_report || null);
      setContentPlan(res.content_plan);
      setPublication(null);
      setAnalytics(null);
      setRecommendations(null);
      setStage("awaiting_human");
      if (generatedPosts.length > 1) {
        setNotice(
          `Tout a ete genere ensemble (${generatedPosts.length} posts) ! Vous pouvez tout valider & programmer en 1 clic.`
        );
        setActiveTab("calendar");
      } else {
        setNotice("Agents 1 a 7 termines ! Le post attend votre validation humaine.");
        setActiveTab("validation");
      }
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
    target: "content" | "visual" | "both" = "content",
    targetPlatforms?: Array<"facebook" | "instagram">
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
        const platformsToSend =
          targetPlatforms && targetPlatforms.length > 0 ? targetPlatforms : [decided.platform];
        const pubRes = await publishPost(decided.id, platformsToSend);
        setCurrentPost(pubRes.post);
        setPublication(pubRes.publication_results);
        setAnalytics(pubRes.analytics_report);
        setRecommendations(pubRes.recommendations);
        const results = pubRes.publication_results?.results || [];
        const failed = results.filter((r) => r.status === "failed");
        const publishedOk = results.some((r) => r.status === "published");
        if (publishedOk && failed.length === 0) {
          setStage("completed");
          setNotice("Post approuve et publie reellement (Agents 8 → 10) !");
          setActiveTab("analytics");
        } else {
          setStage("awaiting_human");
          const errMsg = failed.map((f) => `${f.platform}: ${f.error || "echec"}`).join(" | ");
          setError(`Echec de publication Meta : ${errMsg || "verifiez vos permissions Meta."}`);
        }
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

  async function handleUploadMedia(file: File) {
    if (!currentPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const updated = await uploadPostMedia(currentPost.id, file);
      setCurrentPost(updated);
      setVisualAsset(null);
      setNotice(
        `Media importe (${updated.format || "video"}) sur '${updated.title}'. Pret pour validation et publication sur Facebook / Instagram.`
      );
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de l'import du media");
    } finally {
      setBusy(false);
    }
  }

  async function handleSchedulePostFromValidation(scheduledAtIso: string, comment: string) {
    if (!currentPost) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const decided = await submitDecision(currentPost.id, {
        decision: "approve",
        comment: comment || "Approuve et programme dans le calendrier",
        schedule: true,
        scheduled_at: scheduledAtIso,
      });
      setCurrentPost(decided);
      setNotice("Post approuve et programme dans le calendrier ! Il sera publie automatiquement a l'heure prevue.");
      setActiveTab("calendar");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la programmation");
    } finally {
      setBusy(false);
    }
  }

  async function handleUpdateSchedule(postId: string, scheduledAtIso: string) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const updated = await editPost(postId, { scheduled_at: scheduledAtIso });
      if (currentPost?.id === postId) setCurrentPost(updated);
      setNotice("Date de publication mise a jour dans le calendrier.");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la mise a jour de la date");
    } finally {
      setBusy(false);
    }
  }

  async function handleApproveSchedule(postId: string, scheduledAtIso: string) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const updated = await submitDecision(postId, {
        decision: "approve",
        comment: "Valide et programme depuis le calendrier",
        schedule: true,
        scheduled_at: scheduledAtIso,
      });
      if (currentPost?.id === postId) setCurrentPost(updated);
      setNotice("Post valide et programme pour publication automatique !");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la programmation");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublishFromCalendar(postId: string) {
    const targetPost = posts.find((p) => p.id === postId);
    setError("");
    setNotice("");
    setBusy(true);
    setStage("running_post");
    try {
      const pubRes = await publishPost(postId, targetPost ? [targetPost.platform] : undefined);
      setCurrentPost(pubRes.post);
      setPublication(pubRes.publication_results);
      setAnalytics(pubRes.analytics_report);
      setRecommendations(pubRes.recommendations);
      const results = pubRes.publication_results?.results || [];
      const failed = results.filter((r) => r.status === "failed");
      const publishedOk = results.some((r) => r.status === "published");
      if (publishedOk && failed.length === 0) {
        setStage("completed");
        setNotice(`Post publie reellement sur ${pubRes.post.platform} (Agents 8 → 10) !`);
      } else {
        setStage("awaiting_human");
        const errMsg = failed.map((f) => `${f.platform}: ${f.error || "echec"}`).join(" | ");
        setError(`Echec de publication sur ${pubRes.post.platform} : ${errMsg || "verifiez votre token/permissions."}`);
      }
      await loadWorkspace();
    } catch (err) {
      setStage("awaiting_human");
      setError(err instanceof Error ? err.message : "Erreur lors de la publication");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunDueScheduler() {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const res = await runDueScheduler();
      if (res.published_count > 0) {
        setNotice(`${res.published_count} post(s) programme(s) publie(s) automatiquement !`);
      } else {
        setNotice("Aucun post programme n'est encore arrive a echeance.");
      }
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur du planificateur automatique");
    } finally {
      setBusy(false);
    }
  }

  async function handleBulkApproveSchedule(
    campaignId: string,
    schedules?: Record<string, string>
  ) {
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const updatedList = await bulkApproveAndSchedule(campaignId, {
        comment: "Plan hebdomadaire valide et programme ensemble",
        schedules,
      });
      if (updatedList.length > 0 && currentPost) {
        const refreshed = updatedList.find((u) => u.id === currentPost.id);
        if (refreshed) setCurrentPost(refreshed);
      }
      setNotice(
        `${updatedList.length} post(s) approuve(s) et programme(s) dans le calendrier ! Publication automatique a la date prevue.`
      );
      setActiveTab("calendar");
      await loadWorkspace();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la programmation groupee");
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
                  <label>Campagne cible (optionnel : laisse sur automatique pour tout generer en 1 clic)</label>
                  <select
                    value={selectedCampaignId}
                    onChange={(e) => setSelectedCampaignId(e.target.value)}
                  >
                    <option value="">-- Creer automatiquement avec le nom/objectif ci-contre --</option>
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
                    rows={5}
                    required
                    minLength={5}
                    value={businessDesc}
                    onChange={(e) => setBusinessDesc(e.target.value)}
                  />
                </div>

                <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
                  <button
                    type="button"
                    className={`btn ${planMode === "weekly" ? "btn-primary" : "btn-ghost"}`}
                    onClick={() => setPlanMode("weekly")}
                  >
                    Plan complet semaine (multi-posts)
                  </button>
                  <button
                    type="button"
                    className={`btn ${planMode === "single" ? "btn-primary" : "btn-ghost"}`}
                    onClick={() => setPlanMode("single")}
                  >
                    Post unique
                  </button>
                </div>

                <div className="grid-2">
                  <div className="field">
                    <label>Plateforme cible</label>
                    <select
                      value={platformScope}
                      onChange={(e) =>
                        setPlatformScope(e.target.value as "facebook" | "instagram" | "both")
                      }
                    >
                      <option value="facebook">Facebook</option>
                      <option value="instagram">Instagram</option>
                      <option value="both">Facebook + Instagram (Les deux ensemble)</option>
                    </select>
                  </div>
                  <div className="field">
                    <label>Date de debut du calendrier</label>
                    <input
                      type="date"
                      value={startDate}
                      onChange={(e) => setStartDate(e.target.value)}
                    />
                  </div>
                </div>

                {planMode === "weekly" ? (
                  <div className="kpi-box" style={{ background: "#f8fafc", marginBottom: 14 }}>
                    <div style={{ fontWeight: 600, marginBottom: 8 }}>
                      Repartition des formats ({imageCount + videoCount + carouselCount} post(s) sur {weeks} semaine(s))
                    </div>
                    <div className="grid-3">
                      <div className="field" style={{ marginBottom: 0 }}>
                        <label>Nombre d&apos;Images</label>
                        <input
                          type="number"
                          min={0}
                          max={7}
                          value={imageCount}
                          onChange={(e) => setImageCount(Number(e.target.value))}
                        />
                      </div>
                      <div className="field" style={{ marginBottom: 0 }}>
                        <label>Nombre de Videos MP4</label>
                        <input
                          type="number"
                          min={0}
                          max={7}
                          value={videoCount}
                          onChange={(e) => setVideoCount(Number(e.target.value))}
                        />
                      </div>
                      <div className="field" style={{ marginBottom: 0 }}>
                        <label>Carrousels</label>
                        <input
                          type="number"
                          min={0}
                          max={7}
                          value={carouselCount}
                          onChange={(e) => setCarouselCount(Number(e.target.value))}
                        />
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="grid-2">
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
                      <label>Posts / semaine</label>
                      <input
                        type="number"
                        min={1}
                        max={14}
                        value={postsPerWeek}
                        onChange={(e) => setPostsPerWeek(Number(e.target.value))}
                      />
                    </div>
                  </div>
                )}

                <div className="grid-2">
                  <div className="field">
                    <label>Moteur visuel</label>
                    <select value={imageProvider} onChange={(e) => setImageProvider(e.target.value)}>
                      <option value="pollinations">Pollinations FLUX (Gratuit)</option>
                      <option value="creatomate">Creatomate Pro (Videos &amp; Motion Design)</option>
                      <option value="comfyui">ComfyUI Kaggle / Colab GPU (Images &amp; Videos IA)</option>
                      <option value="local">Studio Editorial Local</option>
                      <option value="together">Together FLUX.1-schnell</option>
                      <option value="fal">fal.ai FLUX Pro / Video (credits requis)</option>
                      <option value="openai">OpenAI Images (credits requis)</option>
                      <option value="gemini">Google Imagen 3 (facturation requise)</option>
                    </select>
                  </div>
                  <div className="field">
                    <label>Nombre de semaines</label>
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

                <button type="submit" className="btn btn-primary" disabled={busy}>
                  <Play size={16} />
                  {busy
                    ? "Generation complete de tous les posts et visuels en cours..."
                    : "Tout generer ensemble (Textes + Visuels + Calendrier)"}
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
            campaignPosts={
              currentPost
                ? posts
                    .filter((p) => p.campaign_id === currentPost.campaign_id)
                    .sort((a, b) =>
                      (a.scheduled_at || a.created_at || "").localeCompare(
                        b.scheduled_at || b.created_at || ""
                      )
                    )
                : []
            }
            draft={currentDraft}
            visualAsset={visualAsset}
            qualityReport={qualityReport}
            busy={busy}
            onSelectPost={(p) => {
              setCurrentPost(p);
              setCurrentDraft(null);
              setVisualAsset(null);
              setQualityReport(p.quality_report || null);
            }}
            onBulkApproveSchedule={(cid) => handleBulkApproveSchedule(cid)}
            onUploadMedia={handleUploadMedia}
            onSaveEdit={handleSaveEdit}
            onDecision={handleDecision}
            onSchedulePost={handleSchedulePostFromValidation}
          />
        )}

        {activeTab === "calendar" && (
          <CalendarPanel
            plan={contentPlan}
            posts={posts}
            busy={busy}
            onUpdateSchedule={handleUpdateSchedule}
            onApproveSchedule={handleApproveSchedule}
            onBulkApproveSchedule={handleBulkApproveSchedule}
            onPublishNow={handlePublishFromCalendar}
            onRunDueScheduler={handleRunDueScheduler}
            onSelectPost={(p) => {
              setCurrentPost(p);
              setCurrentDraft(null);
              setVisualAsset(null);
              setQualityReport(p.quality_report || null);
              setActiveTab("validation");
            }}
          />
        )}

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
            metaMockMode={metaMockMode}
            onRefreshWorkspace={loadWorkspace}
            onConnect={handleConnectSocial}
            onDelete={handleDeleteSocial}
          />
        )}
      </main>
    </div>
  );
}

export default App;
