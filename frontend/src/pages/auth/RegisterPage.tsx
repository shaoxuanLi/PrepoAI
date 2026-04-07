import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Languages } from "lucide-react";

import { registerUser } from "../../api/client";

export function RegisterPage(): JSX.Element {
  const navigate = useNavigate();
  const { t, i18n } = useTranslation();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      await registerUser(username, email, password, 1);
      navigate("/");
    } catch {
      setError(t("registerError"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <button
        className="lang-switch"
        type="button"
        onClick={() => i18n.changeLanguage(i18n.language === "zh" ? "en" : "zh")}
      >
        <Languages size={16} />
        {t("language")}: {i18n.language.toUpperCase()}
      </button>
      <form className="auth-card" onSubmit={onSubmit}>
        <h1>{t("createAccount")}</h1>

        {error && <p className="auth-error">{error}</p>}

        <label>
          {t("username")}
          <input value={username} onChange={(event) => setUsername(event.target.value)} required minLength={3} />
        </label>

        <label>
          {t("email")}
          <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        </label>

        <label>
          {t("password")}
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            minLength={6}
          />
        </label>

        <button type="submit" className="primary-btn" disabled={loading}>
          {loading ? t("registering") : t("register")}
        </button>
        <span>
          {t("alreadyHaveAccount")} <Link to="/">{t("logIn")}</Link>
        </span>
      </form>
    </div>
  );
}
