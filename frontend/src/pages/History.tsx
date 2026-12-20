import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorBox, Loading, ScoreBar } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useLiveEvents } from "../hooks/useLive";
import { dateTime, decisionLabel, mad } from "../format";

/** Cas déjà traités par un admin : la mémoire des décisions passées. */
export default function History() {
  const alerts = useAsync(() => api.listAlerts("closed"));
  useLiveEvents((e) => {
    if (e.type === "alert.updated") void alerts.reload();
  });

  const rows = [...(alerts.data ?? [])].sort((a, b) => (b.decidedAt ?? "").localeCompare(a.decidedAt ?? ""));

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Historique des cas</h1>
          <p className="muted">Alertes traitées, avec la décision prise.</p>
        </div>
      </div>
      <section className="card card--flush">
        {alerts.loading && !alerts.data ? (
          <div className="pad">
            <Loading />
          </div>
        ) : alerts.error ? (
          <div className="pad">
            <ErrorBox message={alerts.error} onRetry={alerts.reload} />
          </div>
        ) : rows.length === 0 ? (
          <p className="empty">Aucun cas traité pour le moment.</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Décidé le</th>
                  <th scope="col">Transaction</th>
                  <th scope="col">Client → Bénéficiaire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Score</th>
                  <th scope="col">Raison</th>
                  <th scope="col">Décision</th>
                  <th scope="col" className="num">Détail</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <td>{a.decidedAt ? dateTime(a.decidedAt) : "—"}</td>
                    <th scope="row">{a.transactionId}</th>
                    <td>
                      {a.senderName} → {a.receiverName}
                    </td>
                    <td className="num strong">{mad(a.amount)}</td>
                    <td>
                      <ScoreBar value={a.fraudScore} />
                    </td>
                    <td className="wrap">{a.mainReason}</td>
                    <td>
                      <span className={`decision-tag decision-tag--${a.decision}`}>{a.decision ? decisionLabel[a.decision] : "—"}</span>
                    </td>
                    <td className="num">
                      <Link to={`/alerts/${a.id}`}>Voir</Link>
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
