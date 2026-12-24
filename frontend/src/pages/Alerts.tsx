import { Link } from "react-router-dom";
import { api, type Payment } from "../api/platform";
import { ErrorBox, Loading, RiskBadge, StatusBadge } from "../components/ui";
import { dateTime, formatAmount, INVESTIGATION_NAMES } from "../format";
import { useAsync } from "../hooks/useAsync";
import { usePolling } from "../hooks/usePolling";

const investigation = (a: Payment) => (a.investigationStatus ? INVESTIGATION_NAMES[a.investigationStatus] : "En file d'attente");

/** File de travail de l'analyste : les paiements suspects, du plus risqué au moins risqué. */
export default function Alerts() {
  const alerts = useAsync(() => api.alerts("open"));
  const stats = useAsync(() => api.stats());
  usePolling(alerts.reload, 3000);
  usePolling(stats.reload, 3000);
  const s = stats.data;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Alertes</h1>
          <p className="muted">Paiements suspects mis en attente, du plus risqué au moins risqué.</p>
        </div>
        <dl className="kpis">
          <div>
            <dt>Paiements aujourd'hui</dt>
            <dd>{s ? s.paymentsToday : "—"}</dd>
          </div>
          <div>
            <dt>Acceptés automatiquement</dt>
            <dd>{s ? s.autoApprovedToday : "—"}</dd>
          </div>
          <div>
            <dt>À traiter</dt>
            <dd className={s?.toReview ? "risk--high" : ""}>{s ? s.toReview : "—"}</dd>
          </div>
          <div>
            <dt>Attente client</dt>
            <dd>{s ? s.waitingClient : "—"}</dd>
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
          <p className="empty">
            Aucune alerte à traiter. Pour en créer une, envoyez un paiement suspect depuis le <Link to="/simulator">simulateur</Link>.
          </p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Reçu le</th>
                  <th scope="col">N°</th>
                  <th scope="col">Client → Destinataire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Pourquoi</th>
                  <th scope="col">Enquête des agents</th>
                  <th scope="col">Risque</th>
                  <th scope="col">Statut</th>
                  <th scope="col" className="num">Action</th>
                </tr>
              </thead>
              <tbody>
                {alerts.data.map((a) => (
                  <tr key={a.txId}>
                    <td>{a.createdAt && dateTime(a.createdAt)}</td>
                    <th scope="row">{a.txId}</th>
                    <td>
                      {a.sourceId} → {a.targetId}
                    </td>
                    <td className="num strong">{formatAmount(a.amount)}</td>
                    <td className="wrap">{a.reasons[0]}{a.reasons.length > 1 && ` (+${a.reasons.length - 1})`}</td>
                    <td>{investigation(a)}</td>
                    <td>
                      <RiskBadge level={a.riskLevel} />
                    </td>
                    <td>
                      <StatusBadge status={a.status} />
                    </td>
                    <td className="num">
                      <Link to={`/alerts/${a.txId}`} className="strong">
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
    </>
  );
}
