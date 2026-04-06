import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { loginUser, fetchMe } from "../../api/client";
import { UserRole } from "../../types/domain";

export function LoginPage(): JSX.Element {
  const navigate = useNavigate();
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
      setError("用户名或密码错误");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={onSubmit}>
        <h1>PreproAI</h1>
        <p>Sign in to continue annotation workflow</p>

        {error && <p className="auth-error">{error}</p>}

        <label>
          Username
          <input value={username} onChange={(event) => setUsername(event.target.value)} required />
        </label>

        <label>
          Password
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            minLength={6}
          />
        </label>

        <button type="submit" className="primary-btn" disabled={loading}>
          {loading ? "Logging in..." : "Log In"}
        </button>
        <span>
          No account? <Link to="/register">Register</Link>
        </span>
      </form>
    </div>
  );
}
