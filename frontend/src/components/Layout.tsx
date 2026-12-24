import { Link, NavLink, Outlet } from "react-router-dom";
import { api } from "../api/platform";
import { useAsync } from "../hooks/useAsync";
import { usePolling } from "../hooks/usePolling";
import { LadybugMark } from "./art";

const PAGES = [
  { to: "/", label: "Accueil" },
  { to: "/alerts", label: "Alertes" },
  { to: "/transactions", label: "Transactions" },
  { to: "/history", label: "Historique" },
  { to: "/simulator", label: "Simulateur" },
];

export default function Layout() {
  const health = useAsync(() => api.health());
  usePolling(health.reload, 10_000);
  const ok = !health.error && health.data?.database === "connected";
  const label = health.error ? "Backend éteint" : !health.data ? "Connexion…" : ok ? "Base connectée" : "Base éteinte";

  return (
    <div className="app">
      <header className="topbar">
        <div className="container topbar__inner">
          <Link to="/" className="brand">
            <LadybugMark />
            FinSwarm
          </Link>
          <nav className="nav" aria-label="Navigation principale">
            {PAGES.map((p) => (
              <NavLink key={p.to} to={p.to} end={p.to === "/"} className={({ isActive }) => `nav__link${isActive ? " nav__link--active" : ""}`}>
                {p.label}
              </NavLink>
            ))}
          </nav>
          <span className="pill">
            <span className={`dot ${ok ? "dot--ok" : health.loading ? "" : "dot--ko"}`} />
            {label}
          </span>
        </div>
      </header>
      <main className="container main">
        <Outlet />
      </main>
    </div>
  );
}
