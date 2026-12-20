import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type AlertStatus } from "../api";
import { ErrorBox, Loading, ScoreBar } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useLiveEvents } from "../hooks/useLive";
import { decisionLabel, mad, shortTime } from "../format";

type Filter = AlertStatus | "all";
const FILTERS: Array<{ id: Filter; label: string }> = [
  { id: "open", label: "À traiter" },
  { id: "closed", label: "Traitées" },
  { id: "all", label: "Toutes" },
];

export default function Alerts() {
  const [filter, setFilter] = useState<Filter>("open");
  const [query, setQuery] = useState("");
  const alerts = useAsync(() => api.listAlerts(filter), [filter]);
  const stats = useAsync(() => api.stats());

  useLiveEvents((e) => {
    if (e.type.startsWith("alert.") || e.type === "transaction.created") {
      void alerts.reload();
      void stats.reload();
    }
  });

  const q = query.trim().toLowerCase();
  const rows = (alerts.data ?? []).filter(
    (a) => !q || [a.transactionId, a.senderName, a.receiverName].some((v) => v.toLowerCase().includes(q)),
  );
  const s = stats.data;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Alertes</h1>
          <p className="muted">Transactions mises en attente par l'Agent de détection.</p>
        </div>
        <dl className="kpis">
          <div>
            <dt>Transactions aujourd'hui</dt>
            <dd>{s ? s.transactionsToday.toLocaleString("fr-FR") : "—"}</dd>
          </div>
          <div>
            <dt>À traiter</dt>
            <dd className={s && s.openAlerts > 0 ? "risk--high" : ""}>{s ? s.openAlerts : "—"}</dd>
          </div>
          <div>
            <dt>Bloquées</dt>
            <dd>{s ? s.blocked : "—"}</dd>
          </div>
          <div>
            <dt>Délai moyen de décision</dt>
            <dd>{s?.avgDecisionMinutes != null ? `${s.avgDecisionMinutes} min` : "—"}</dd>
          </div>
        </dl>
      </div>

      <section className="card card--flush">
        <div className="toolbar">
          <div className="tabs" role="tablist" aria-label="Filtrer les alertes">
            {FILTERS.map((f) => (
              <button
                key={f.id}
                type="button"
                role="tab"
                aria-selected={filter === f.id}
                className={`tab${filter === f.id ? " tab--active" : ""}`}
                onClick={() => setFilter(f.id)}
              >
                {f.label}
                {f.id === "open" && s ? ` · ${s.openAlerts}` : ""}
              </button>
            ))}
          </div>
          <label className="search">
            <span className="sr-only">Rechercher</span>
            <input placeholder="Rechercher un client ou une transaction" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
        </div>

        {alerts.loading && !alerts.data ? (
          <div className="pad">
            <Loading />
          </div>
        ) : alerts.error ? (
          <div className="pad">
            <ErrorBox message={alerts.error} onRetry={alerts.reload} />
          </div>
        ) : rows.length === 0 ? (
          <p className="empty">{filter === "open" ? "Aucune alerte à traiter. Tout est calme." : "Aucune alerte."}</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Heure</th>
                  <th scope="col">Transaction</th>
                  <th scope="col">Client → Bénéficiaire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Score fraude</th>
                  <th scope="col">Raison principale</th>
                  {filter !== "open" && <th scope="col">Décision</th>}
                  <th scope="col" className="num">Action</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id} className={a.status === "open" && a.fraudScore >= 0.8 ? "row--hot" : ""}>
                    <td>{shortTime(a.createdAt)}</td>
                    <th scope="row">{a.transactionId}</th>
                    <td>
                      {a.senderName} → {a.receiverName}
                    </td>
                    <td className="num strong">{mad(a.amount)}</td>
                    <td>
                      <ScoreBar value={a.fraudScore} />
                    </td>
                    <td className="wrap">{a.mainReason}</td>
                    {filter !== "open" && <td>{a.decision ? decisionLabel[a.decision] : "À traiter"}</td>}
                    <td className="num">
                      <Link to={`/alerts/${a.id}`} className="strong">
                        Ouvrir
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <p className="small muted">Seuil d'alerte : score ≥ 0,50</p>
    </>
  );
}
