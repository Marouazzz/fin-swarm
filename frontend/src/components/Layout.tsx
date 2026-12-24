import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api, USE_MOCK, type Alert } from "../api";
import { useLiveEvents } from "../hooks/useLive";
import { mad } from "../format";

export default function Layout() {
  const [dbOk, setDbOk] = useState<boolean | null>(null);
  const [toast, setToast] = useState<Alert | null>(null);
  const [unread, setUnread] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    api
      .health()
      .then((h) => setDbOk(h.database === "connected"))
      .catch(() => setDbOk(false));
  }, []);

  useLiveEvents((e) => {
    if (e.type === "alert.created") {
      setToast(e.payload);
      setUnread((n) => n + 1);
    }
  });

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 8000);
    return () => window.clearTimeout(t);
  }, [toast]);

  const link = ({ isActive }: { isActive: boolean }) => `nav__link${isActive ? " nav__link--active" : ""}`;

  return (
    <div className="app">
      <header className="topbar">
        <div className="container topbar__inner">
          <span className="brand">FinSwarm</span>
          <nav className="nav" aria-label="Navigation principale">
            <NavLink to="/alerts" className={link} onClick={() => setUnread(0)}>
              Alertes
            </NavLink>
            <NavLink to="/investigations" className={link}>
              Enquêtes
            </NavLink>
            <NavLink to="/transactions" className={link}>
              Transactions
            </NavLink>
            <NavLink to="/simulator" className={link}>
              Simulateur
            </NavLink>
            <NavLink to="/history" className={link}>
              Historique
            </NavLink>
          </nav>
          <span className="pill" title={USE_MOCK ? "Données simulées dans le navigateur" : "Backend FastAPI"}>
            <span className={`dot ${dbOk ? "dot--ok" : dbOk === false ? "dot--ko" : ""}`} />
            {USE_MOCK ? "Mode démo" : dbOk ? "PostgreSQL connecté" : dbOk === false ? "Backend injoignable" : "Connexion…"}
          </span>
          <button
            type="button"
            className="iconbtn"
            aria-label={unread ? `Alertes, ${unread} nouvelle(s)` : "Alertes"}
            onClick={() => {
              setUnread(0);
              navigate("/alerts");
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
              <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
            </svg>
            {unread > 0 && <span className="iconbtn__dot" />}
          </button>
        </div>
      </header>

      <main className="container main">
        <Outlet />
      </main>

      {toast && (
        <div className="toast" role="status">
          <div>
            <b>Nouvelle alerte · {toast.transactionId}</b>
            <div className="small muted">
              {toast.senderName} → {toast.receiverName} · {mad(toast.amount)} · {toast.mainReason}
            </div>
          </div>
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              navigate(`/alerts/${toast.id}`);
              setToast(null);
              setUnread(0);
            }}
          >
            Ouvrir
          </button>
          <button type="button" className="iconbtn" aria-label="Fermer" onClick={() => setToast(null)}>
            ✕
          </button>
        </div>
      )}
    </div>
  );
}
