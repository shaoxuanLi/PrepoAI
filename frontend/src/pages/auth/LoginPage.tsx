import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { Languages } from "lucide-react";

import { loginUser, fetchMe } from "../../api/client";
import { UserRole } from "../../types/domain";

export function LoginPage(): JSX.Element {
  const navigate = useNavigate();
  const { t, i18n } = useTranslation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const tokens = await loginUser(username, password);
      localStorage.setItem("preproai_tokens", JSON.stringify(tokens));

      const user = await fetchMe();
      localStorage.setItem(
        "preproai_user",
        JSON.stringify({ id: user.id, username: user.username, role: user.role, points: user.points })
      );

      const role = user.role as UserRole;
      if (role === "admin") {
        navigate("/admin/cost-monitor");
      } else if (role === "employer") {
        navigate("/employer/projects");
      } else if (role === "auditor") {
        navigate("/auditor/review");
      } else {
        navigate("/annotator/task-square");
      }
    } catch {
      setError(t("loginError"));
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
        <h1>{t("brand")}</h1>
        <p>{t("loginSubtitle")}</p>

        {error && <p className="auth-error">{error}</p>}

        <label>
          {t("username")}
          <input value={username} onChange={(event) => setUsername(event.target.value)} required />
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
          {loading ? t("loggingIn") : t("logIn")}
        </button>
        <span>
          {t("noAccount")} <Link to="/register">{t("register")}</Link>
        </span>
      </form>
    </div>
  );
}
