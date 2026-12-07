import { useState, type FormEvent } from "react";
import { Link2, Trash2 } from "lucide-react";
import type { SocialAccount } from "../types";

interface SocialAccountsPanelProps {
  accounts: SocialAccount[];
  busy: boolean;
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
  onConnect,
  onDelete,
}: SocialAccountsPanelProps) {
  const [platform, setPlatform] = useState<"instagram" | "facebook">("facebook");
  const [accountName, setAccountName] = useState("");
  const [externalId, setExternalId] = useState("");
  const [accessToken, setAccessToken] = useState("");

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

  return (
    <div className="grid-2">
      <div className="card">
        <h2 style={{ marginTop: 0, display: "flex", alignItems: "center", gap: 8 }}>
          <Link2 size={20} />
          Connecter un compte Meta
        </h2>
        <p style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
          Le token est chiffre en base PostgreSQL et n&apos;est jamais renvoye au navigateur. Sans compte
          connecte, l&apos;Agent 8 (Publishing) fonctionne en mode <strong>simulation</strong>.
        </p>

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
              placeholder="Ex: Olive & Co Officiel"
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
          <button type="submit" className="btn btn-primary" disabled={busy}>
            Enregistrer le compte Meta
          </button>
        </form>
      </div>

      <div className="card">
        <h2 style={{ marginTop: 0 }}>Comptes connectes ({accounts.length})</h2>
        {accounts.length === 0 ? (
          <p style={{ color: "var(--muted)" }}>
            Aucun compte Meta connecte pour cette entreprise.
          </p>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {accounts.map((acc) => (
              <div
                key={acc.id}
                className="kpi-box"
                style={{
                  background: "#fff",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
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
                <button
                  type="button"
                  className="btn btn-danger"
                  onClick={() => onDelete(acc.id)}
                  disabled={busy}
                  title="Deconnecter"
                >
                  <Trash2 size={15} />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
