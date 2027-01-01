import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";

export default function Layout() {
  const { user } = useAuth();
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand">
            FF<span>_community</span>
          </Link>
          <nav className="topbar-actions">
            <NavLink to="/ask" className="btn btn-primary btn-small">
              Ask
            </NavLink>
            {user ? (
              <NavLink to="/me" className="user-chip" aria-label={`Your profile: ${user.username}`}>
                <span className="avatar">{user.username.slice(0, 1).toUpperCase()}</span>
                <span className="user-rep">{user.reputation}</span>
              </NavLink>
            ) : (
              <NavLink to="/login" className="btn btn-small">
                Log in
              </NavLink>
            )}
          </nav>
        </div>
      </header>
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}
