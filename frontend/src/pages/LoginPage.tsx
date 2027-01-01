import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, type User } from "../api";
import { useAuth } from "../auth";
import { ErrorMessage, Loading } from "../components/States";

/** Fake login while building: pick a sample user. Real sign-up and login come in Phase 7. */
export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = params.get("next")?.startsWith("/") ? params.get("next")! : "/";
  const [users, setUsers] = useState<User[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<User[]>("/auth/dev-users")
      .then(setUsers)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Couldn't load users"));
  }, []);

  async function choose(username: string) {
    await login(username);
    navigate(next, { replace: true });
  }

  return (
    <>
      <h1 className="page-title">Log in</h1>
      <p className="hint">Development login: pick a sample user. Real accounts come later.</p>
      {error && <ErrorMessage message={error} />}
      {!users && !error && <Loading rows={2} />}
      <div className="user-list">
        {users?.map((u) => (
          <button key={u.id} type="button" className="card user-option" onClick={() => choose(u.username)}>
            <span className="avatar">{u.username.slice(0, 1).toUpperCase()}</span>
            <span>{u.username}</span>
            <span className="muted">{u.reputation} rep</span>
          </button>
        ))}
      </div>
    </>
  );
}
