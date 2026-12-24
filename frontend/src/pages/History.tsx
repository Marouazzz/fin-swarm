import { Link } from "react-router-dom";
import { api } from "../api/platform";
import { ErrorBox, Loading, RiskBadge } from "../components/ui";
import { dateTime, formatAmount, STATUS_NAMES } from "../format";
import { useAsync } from "../hooks/useAsync";

/** Alertes traitées. Les agents s'en servent comme cas connus pour les prochaines enquêtes. */
export default function History() {
  const alerts = useAsync(() => api.alerts("closed"));
  const stats = useAsync(() => api.stats());
  const s = stats.data;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Historique</h1>
          <p className="muted">Alertes traitées. Les agents réutilisent ces décisions dans leurs prochaines enquêtes.</p>
        </div>
        <dl className="kpis">
          <div>
            <dt>Fraudes bloquées</dt>
            <dd>{s ? s.confirmedFrauds : "—"}</dd>
          </div>
          <div>
            <dt>Argent bloqué</dt>
            <dd>{s ? formatAmount(s.blockedAmount) : "—"}</dd>
          </div>
          <div>
            <dt>Fausses alertes</dt>
            <dd>{s ? s.falseAlerts : "—"}</dd>
          </div>
        </dl>
      </div>
      <section className="card card--flush">
        {alerts.error ? (
          <div className="pad">
            <ErrorBox message={alerts.error} onRetry={alerts.reload} />
          </div>
        ) : !alerts.data ? (
          <div className="pad">
            <Loading />
          </div>
        ) : alerts.data.length === 0 ? (
          <p className="empty">Aucune alerte traitée pour le moment.</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Décidé le</th>
                  <th scope="col">N°</th>
                  <th scope="col">Client → Destinataire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Risque</th>
                  <th scope="col">Décision</th>
                  <th scope="col" className="num">Dossier</th>
                </tr>
              </thead>
              <tbody>
                {alerts.data.map((a) => (
                  <tr key={a.txId}>
                    <td>{a.decidedAt && dateTime(a.decidedAt)}</td>
                    <th scope="row">{a.txId}</th>
                    <td>
                      {a.sourceId} → {a.targetId}
                    </td>
                    <td className="num strong">{formatAmount(a.amount)}</td>
                    <td>
                      <RiskBadge level={a.riskLevel} />
                    </td>
                    <td>{a.status && <span className={`decision-tag decision-tag--${a.status}`}>{STATUS_NAMES[a.status]}</span>}</td>
                    <td className="num">
                      <Link to={`/alerts/${a.txId}`}>Voir</Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
