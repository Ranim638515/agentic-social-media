import { useState, type FormEvent } from "react";
import { Sparkles } from "lucide-react";
import { loginUser, registerUser } from "../api";

interface AuthScreenProps {
  onAuthenticated: () => Promise<void>;
}

export function AuthScreen({ onAuthenticated }: AuthScreenProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [companyName, setCompanyName] = useState("");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "login") {
        await loginUser(email.trim(), password);
      } else {
        await registerUser({
          company_name: companyName.trim(),
          full_name: fullName.trim(),
          email: email.trim(),
          password,
        });
      }
      await onAuthenticated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur d'authentification");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        <div className="auth-header">
          <div className="brand-mark">
            <Sparkles size={20} />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.2rem" }}>Agentic AI Social Media</h1>
            <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--muted)" }}>
              Espace SaaS multi-tenant (Ranim &amp; Emna)
            </p>
          </div>
        </div>

        <div className="tabs">
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => {
              setMode("login");
              setError("");
            }}
          >
            Connexion
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "register" ? "active" : ""}`}
            onClick={() => {
              setMode("register");
              setError("");
            }}
          >
            Nouvelle entreprise
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <>
              <div className="field">
                <label>Nom de l&apos;entreprise (Tenant)</label>
                <input
                  required
                  minLength={2}
                  placeholder="Ex: Olive & Co"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Nom complet</label>
                <input
                  placeholder="Ex: Ranim"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
            </>
          )}

          <div className="field">
            <label>Email</label>
            <input
              type="email"
              required
              placeholder="ranim@entreprise.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field">
            <label>Mot de passe</label>
            <input
              type="password"
              required
              minLength={8}
              placeholder="Minimum 8 caracteres"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%" }} disabled={loading}>
            {loading
              ? "Connexion en cours..."
              : mode === "login"
                ? "Se connecter"
                : "Creer mon espace entreprise"}
          </button>
        </form>
      </div>
    </div>
  );
}
