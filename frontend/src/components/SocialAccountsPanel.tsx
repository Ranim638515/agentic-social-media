import { useState, type FormEvent } from "react";
import { CheckCircle2, Link2, Search, ShieldCheck, Trash2 } from "lucide-react";
import {
  connectFacebookPageByToken,
  discoverFacebookPages,
  verifySocialAccount,
} from "../api";
import type { DiscoveredFacebookPage, SocialAccount, VerifySocialResult } from "../types";

interface SocialAccountsPanelProps {
  accounts: SocialAccount[];
  busy: boolean;
  metaMockMode: boolean;
  onRefreshWorkspace: () => Promise<void>;
  onConnect: (payload: {
    platform: "instagram" | "facebook";
    account_name: string;
    external_id: string;
    access_token: string;
  }) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
}

export function SocialAccountsPanel({
  accounts,
  busy,
  metaMockMode,
  onRefreshWorkspace,
  onConnect,
  onDelete,
}: SocialAccountsPanelProps) {
  const [quickToken, setQuickToken] = useState("");
  const [connectIg, setConnectIg] = useState(true);
  const [discoveredPages, setDiscoveredPages] = useState<DiscoveredFacebookPage[]>([]);
  const [localBusy, setLocalBusy] = useState(false);
  const [localError, setLocalError] = useState("");
  const [localNotice, setLocalNotice] = useState("");
  const [verifyMap, setVerifyMap] = useState<Record<string, VerifySocialResult>>({});

  const [platform, setPlatform] = useState<"instagram" | "facebook">("facebook");
  const [accountName, setAccountName] = useState("");
  const [externalId, setExternalId] = useState("");
  const [accessToken, setAccessToken] = useState("");

  async function handleDiscoverPages() {
    setLocalError("");
    setLocalNotice("");
    setLocalBusy(true);
    try {
      const found = await discoverFacebookPages(quickToken.trim());
      setDiscoveredPages(found);
      if (found.length === 0) {
        setLocalError("Aucune Page Facebook trouvee. Verifiez la permission pages_show_list.");
      } else if (found.some((p) => p.has_pages_manage_posts === false)) {
        setLocalError(
          "Page(s) detectee(s), mais votre token n'inclut pas encore 'pages_manage_posts' (obligatoire pour publier textes/images sur Facebook). Ajoutez 'pages_manage_posts' dans votre App Meta (Cas d'utilisation -> Gerer tout sur votre Page)."
        );
      } else {
        setLocalNotice(`${found.length} Page(s) Facebook detectee(s). Cliquez sur Connecter ci-dessous.`);
      }
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Erreur de detection Meta");
    } finally {
      setLocalBusy(false);
    }
  }

  async function handleConnectDiscovered(pageId: string) {
    setLocalError("");
    setLocalNotice("");
    setLocalBusy(true);
    try {
      const saved = await connectFacebookPageByToken({
        access_token: quickToken.trim(),
        page_id: pageId,
        connect_instagram: connectIg,
      });
      setLocalNotice(
        `Connecte avec succes : ${saved.map((s) => `${s.account_name} (${s.platform})`).join(" + ")}.`
      );
      setQuickToken("");
      setDiscoveredPages([]);
      setVerifyMap({});
      await onRefreshWorkspace();
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Impossible de connecter la Page");
    } finally {
      setLocalBusy(false);
    }
  }

  async function handleVerify(accId: string) {
    setLocalError("");
    setLocalNotice("");
    setLocalBusy(true);
    try {
      const res = await verifySocialAccount(accId);
      setVerifyMap((prev) => ({ ...prev, [accId]: res }));
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : "Echec de verification Meta");
    } finally {
      setLocalBusy(false);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    await onConnect({
      platform,
      account_name: accountName.trim(),
      external_id: externalId.trim(),
      access_token: accessToken.trim(),
    });
    setAccountName("");
    setExternalId("");
    setAccessToken("");
  }

  const isDisabled = busy || localBusy;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className={`alert ${metaMockMode ? "alert-info" : "alert-success"}`} style={{ marginBottom: 0 }}>
        {metaMockMode ? (
          <>
            <strong>Mode Simulation Meta actif (META_MOCK_MODE=true) :</strong> les publications restent simulees.
            Passez <code>META_MOCK_MODE=false</code> dans <code>.env</code> pour publier reellement sur Facebook.
          </>
        ) : (
          <>
            <strong>Mode Reel Meta Graph API actif :</strong> des qu&apos;une vraie Page Facebook (avec token{" "}
            <code>EAA...</code>) est liee ci-dessous, la publication et le planificateur envoient directement sur votre
            Page Facebook (texte, images locales et videos MP4).
          </>
        )}
      </div>

      {localError && <div className="alert alert-error">{localError}</div>}
      {localNotice && <div className="alert alert-success">{localNotice}</div>}

      <div className="grid-2">
        <div className="card">
          <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
            <Link2 size={20} />
            Lier une vraie Page Facebook
          </h2>

          <div className="kpi-box" style={{ background: "#f8fafc", marginBottom: 16 }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>
              Option 1 (Rapide) — Detection automatique via Token Meta
            </div>
            <p style={{ margin: "0 0 10px 0", fontSize: "0.83rem", color: "var(--muted)" }}>
              Sur{" "}
              <a
                href="https://developers.facebook.com/tools/explorer/"
                target="_blank"
                rel="noreferrer"
                style={{ color: "var(--primary)", fontWeight: 600 }}
              >
                Meta Graph API Explorer
              </a>
              , generez un token avec les permissions <code>pages_show_list</code>,{" "}
              <code>pages_manage_posts</code> et <code>pages_read_engagement</code>, puis collez-le ici :
            </p>
            <div className="field" style={{ marginBottom: 8 }}>
              <label>Token Meta (User Token ou Page Token EAA...)</label>
              <input
                type="password"
                placeholder="EAA..."
                value={quickToken}
                onChange={(e) => setQuickToken(e.target.value)}
              />
            </div>
            <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.84rem", marginBottom: 10 }}>
              <input
                type="checkbox"
                checked={connectIg}
                onChange={(e) => setConnectIg(e.target.checked)}
              />
              <span>Lier aussi le compte Instagram Business associe (si present)</span>
            </label>
            <button
              type="button"
              className="btn btn-primary"
              disabled={isDisabled || quickToken.trim().length < 10}
              onClick={handleDiscoverPages}
            >
              <Search size={15} />
              Detecter mes Pages Facebook
            </button>

            {discoveredPages.length > 0 && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8, marginTop: 12 }}>
                {discoveredPages.map((pg) => (
                  <div
                    key={pg.page_id}
                    style={{
                      background: "#fff",
                      border: "1px solid var(--border)",
                      borderRadius: 8,
                      padding: 10,
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: 8,
                    }}
                  >
                    <div>
                      <strong>{pg.name}</strong>
                      <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                        Page ID : {pg.page_id}
                        {pg.category ? ` · ${pg.category}` : ""}
                        {pg.instagram_username ? ` · IG @${pg.instagram_username}` : ""}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="btn btn-success"
                      disabled={isDisabled}
                      onClick={() => handleConnectDiscovered(pg.page_id)}
                    >
                      <CheckCircle2 size={15} />
                      Connecter
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          <details>
            <summary style={{ cursor: "pointer", fontWeight: 600, marginBottom: 10 }}>
              Option 2 — Saisie manuelle (Page ID + Access Token)
            </summary>
            <form onSubmit={handleSubmit}>
              <div className="field">
                <label>Plateforme</label>
                <select
                  value={platform}
                  onChange={(e) => setPlatform(e.target.value as "instagram" | "facebook")}
                >
                  <option value="facebook">Facebook Page</option>
                  <option value="instagram">Instagram Business</option>
                </select>
              </div>
              <div className="field">
                <label>Nom du compte / de la page</label>
                <input
                  required
                  placeholder="Ex: Ma Boutique Officielle"
                  value={accountName}
                  onChange={(e) => setAccountName(e.target.value)}
                />
              </div>
              <div className="field">
                <label>
                  {platform === "facebook" ? "Facebook Page ID" : "Instagram Business Account ID"}
                </label>
                <input
                  required
                  placeholder="Ex: 123456789012345"
                  value={externalId}
                  onChange={(e) => setExternalId(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Meta Graph API Access Token</label>
                <input
                  type="password"
                  required
                  minLength={10}
                  placeholder="EAA..."
                  value={accessToken}
                  onChange={(e) => setAccessToken(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-ghost" disabled={isDisabled}>
                Enregistrer manuellement
              </button>
            </form>
          </details>
        </div>

        <div className="card">
          <h2 style={{ marginTop: 0 }}>Comptes connectes ({accounts.length})</h2>
          {accounts.length === 0 ? (
            <p style={{ color: "var(--muted)" }}>
              Aucun compte Meta connecte pour cette entreprise.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {accounts.map((acc) => {
                const v = verifyMap[acc.id];
                return (
                  <div
                    key={acc.id}
                    className="kpi-box"
                    style={{
                      background: "#fff",
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: 8,
                      }}
                    >
                      <div>
                        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                          <span className={`badge ${acc.platform === "instagram" ? "badge-ig" : "badge-fb"}`}>
                            {acc.platform}
                          </span>
                          <strong>{acc.account_name}</strong>
                        </div>
                        <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginTop: 4 }}>
                          ID : {acc.external_id} · Token chiffre : {acc.has_token ? "Oui" : "Non"}
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          type="button"
                          className="btn btn-ghost"
                          onClick={() => handleVerify(acc.id)}
                          disabled={isDisabled}
                          title="Verifier en direct sur Meta"
                        >
                          <ShieldCheck size={15} />
                          Tester
                        </button>
                        <button
                          type="button"
                          className="btn btn-danger"
                          onClick={() => onDelete(acc.id)}
                          disabled={isDisabled}
                          title="Deconnecter"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </div>
                    {v && (
                      <div
                        className="alert alert-success"
                        style={{ margin: 0, padding: "6px 10px", fontSize: "0.82rem" }}
                      >
                        {v.name} ({v.id}) — {v.message}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
