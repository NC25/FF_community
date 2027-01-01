import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";

export default function ProfilePage() {
  const { user, loading, logout } = useAuth();
  const navigate = useNavigate();
  if (loading) return null;
  if (!user) return <Navigate to="/login?next=/me" replace />;
  return (
    <>
      <h1 className="page-title">{user.username}</h1>
      <div className="card">
        <p className="big-number">{user.reputation}</p>
        <p className="muted">reputation</p>
      </div>
      <p className="hint">Your leagues and teams come next (Phase 4).</p>
      <button
        type="button"
        className="btn"
        onClick={() => {
          logout();
          navigate("/");
        }}
      >
        Log out
      </button>
    </>
  );
}
