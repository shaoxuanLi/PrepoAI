import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { registerUser } from "../../api/client";

export function RegisterPage(): JSX.Element {
  const navigate = useNavigate();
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
      await registerUser(username, email, password, 2);
      navigate("/");
    } catch {
      setError("注册失败，用户名或邮箱可能已存在");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={onSubmit}>
        <h1>Create Account</h1>

        {error && <p className="auth-error">{error}</p>}

        <label>
          Username
          <input value={username} onChange={(event) => setUsername(event.target.value)} required minLength={3} />
        </label>

        <label>
          Email
          <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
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
          {loading ? "Registering..." : "Register"}
        </button>
        <span>
          Already have account? <Link to="/">Log In</Link>
        </span>
      </form>
    </div>
  );
}
