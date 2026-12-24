import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { saveAnalyst, useAnalyst } from "../analyst";
import { api } from "../api/platform";
import { formatAmount } from "../format";
import { useAsync } from "../hooks/useAsync";
import { usePolling } from "../hooks/usePolling";
import { Icon, Logo, WebBackdrop } from "./graphics";
import { RiskBadge } from "./ui";

const PAGES = [
  { to: "/", label: "Tableau de bord" },
  { to: "/alerts", label: "Alertes" },
  { to: "/transactions", label: "Transactions" },
  { to: "/analytics", label: "Analyses" },
  { to: "/history", label: "Historique" },
  { to: "/simulator", label: "Simulateur" },
  { to: "/guide", label: "Guide" },
];

export default function Layout() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <WebBackdrop />
      <header className="topbar">
        <div className="container topbar__inner">
          <Link to="/" className="brand">
            <Logo />
            <span>
              FRAUD INTELLIGENCE
              <small>FinSwarm</small>
            </span>
          </Link>
          <nav className="nav" aria-label="Navigation principale">
            {PAGES.map((p) => (
              <NavLink key={p.to} to={p.to} end={p.to === "/"} className={({ isActive }) => `nav__link${isActive ? " nav__link--active" : ""}`}>
                {p.label}
              </NavLink>
            ))}
          </nav>
          <div className="tools">
            <System />
            <Notifications />
            <Profile />
          </div>
        </div>
      </header>
      {/* La clé relance l'animation d'entrée à chaque page. */}
      <main key={pathname} className="container main">
        <Outlet />
      </main>
    </>
  );
}

/** Bouton qui ouvre un petit panneau. Il se ferme avec Échap, un clic ailleurs ou un changement de page. */
function Popover({ label, button, children }: { label: string; button: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const escape = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <div className="pop" ref={ref}>
      <button type="button" className="pop__btn" aria-expanded={open} aria-label={label} title={label} onClick={() => setOpen(!open)}>
        {button}
      </button>
      {open && <div className="pop__panel">{children}</div>}
    </div>
  );
}

function System() {
  const system = useAsync(() => api.system());
  usePolling(system.reload, 15_000);
  const s = system.error ? null : system.data;
  const services = [
    { name: "Backend", ok: system.loading && !s ? null : s !== null, off: "Éteint" },
    { name: "Base de données", ok: s && s.database, off: "Éteinte" },
    { name: "Modèle GNN", ok: s && s.gnn, off: "Éteint" },
    { name: s?.llmModel ? `LLM ${s.llmModel}` : "LLM", ok: s && s.llm, off: "Indisponible" },
  ];
  const label = system.error
    ? "Backend éteint"
    : !s
      ? "Connexion…"
      : !s.database
        ? "Base éteinte"
        : !s.gnn || s.llm === false
          ? "Service en panne"
          : "Système en ligne";
  const color = system.error || (s && !s.database) ? "ko" : !s ? "" : label === "Service en panne" ? "warn" : "ok";
  return (
    <Popover
      label={`État du système : ${label}`}
      button={
        <>
          <span className={`dot dot--${color}`} />
          <span className="pop__text">{label}</span>
        </>
      }
    >
      <h2>État du système</h2>
      <ul className="rows">
        {services.map((x) => (
          <li key={x.name}>
            <span className={`dot ${x.ok ? "dot--ok" : x.ok === false ? "dot--ko" : ""}`} />
            {x.name}
            <span className="muted">{x.ok ? "En ligne" : x.ok === false ? x.off : "Non vérifié"}</span>
          </li>
        ))}
      </ul>
    </Popover>
  );
}

function Notifications() {
  const alerts = useAsync(() => api.alerts("open"));
  usePolling(alerts.reload, 5000);
  const list = (alerts.data ?? []).filter((a) => a.status === "to_review");
  return (
    <Popover
      label={`Notifications : ${list.length} à traiter`}
      button={
        <>
          <Icon name="bell" />
          {list.length > 0 && <span className="badge">{list.length > 99 ? "99+" : list.length}</span>}
        </>
      }
    >
      <h2>Alertes à traiter</h2>
      {alerts.error ? (
        <p className="muted">{alerts.error}</p>
      ) : list.length === 0 ? (
        <p className="muted">Rien à traiter pour le moment.</p>
      ) : (
        <ul className="rows">
          {list.slice(0, 5).map((a) => (
            <li key={a.txId}>
              <Link to={`/alerts/${a.txId}`}>
                <span>
                  N° {a.txId} · <b>{formatAmount(a.amount)}</b>
                </span>
                <RiskBadge level={a.riskLevel} />
              </Link>
            </li>
          ))}
        </ul>
      )}
      <Link to="/alerts" className="btn btn--block">
        Toutes les alertes
      </Link>
    </Popover>
  );
}

function Profile() {
  const analyst = useAnalyst();
  const [name, setName] = useState(analyst);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    saveAnalyst(name);
  };
  return (
    <Popover
      label={analyst ? `Profil : ${analyst}` : "Profil"}
      button={
        <>
          <Icon name="user" />
          {analyst && <span className="pop__text">{analyst.slice(0, 18)}</span>}
        </>
      }
    >
      <h2>Votre profil</h2>
      <form className="form" onSubmit={submit}>
        <label>
          Votre nom
          <input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
        </label>
        <button type="submit" className="btn btn--primary" disabled={name.trim() === analyst}>
          {name.trim() === analyst && analyst ? "Enregistré" : "Enregistrer"}
        </button>
        <p className="small muted">Ce nom est noté avec vos décisions. Il n'est pas protégé par un mot de passe.</p>
      </form>
    </Popover>
  );
}
