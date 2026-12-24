import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/platform";
import { Icon, type IconName } from "../components/graphics";
import NetworkScene from "../components/NetworkScene";
import { Counter, ErrorBox, Loading, RiskBadge, StatusBadge } from "../components/ui";
import { formatAmount, formatPercent } from "../format";
import { useAsync } from "../hooks/useAsync";
import { usePolling } from "../hooks/usePolling";
import { usePerformance } from "../hooks/usePerformance";

const whole = (n: number) => formatAmount(Math.round(n));

function Metric({ icon, label, value, format = whole, hint, alert }: {
  icon: IconName;
  label: string;
  value: number | null | undefined;
  format?: (n: number) => string;
  hint: ReactNode;
  alert?: boolean;
}) {
  return (
    <div className={`metric${alert ? " metric--alert" : ""}`}>
      <span className="metric__label">
        <Icon name={icon} />
        {label}
      </span>
      <span className="metric__value">{value == null ? "—" : <Counter value={value} format={format} />}</span>
      <span className="metric__hint">{hint}</span>
    </div>
  );
}

export default function Dashboard() {
  const analytics = useAsync(() => api.analytics());
  const recent = useAsync(() => api.transactions({ limit: 6 }));
  const { perf, detection, accuracy, note } = usePerformance();
  usePolling(analytics.reload, 10_000);
  usePolling(recent.reload, 5000);
  const a = analytics.data;

  return (
    <>
      <section className="hero">
        <NetworkScene />
        <div className="hero__text">
          <h1>
            L'intelligence <span className="nowrap">anti-fraude</span> pilotée par l'IA
          </h1>
          <p>Surveillez les transactions. Détectez les anomalies. Bloquez les menaces financières.</p>
          <div className="hero__actions">
            <Link to="/alerts" className="btn btn--primary">
              Traiter les alertes
            </Link>
            <Link to="/analytics" className="btn">
              Voir les analyses
            </Link>
          </div>
        </div>
      </section>

      {analytics.error && <ErrorBox message={analytics.error} onRetry={analytics.reload} />}

      <section className="metrics" aria-label="Chiffres clés">
        <Metric icon="activity" label="Transactions dans la base" value={a?.total} hint={a ? `dont ${formatAmount(a.unknown)} au résultat inconnu` : "Chargement"} />
        <Metric icon="shield" label="Fraudes confirmées" value={a?.fraud} alert hint={a ? `${formatPercent(a.fraud / (a.fraud + a.legitimate || 1))} des résultats connus` : "Chargement"} />
        <Metric icon="target" label="Fraudes détectées par les règles" value={detection} format={formatPercent} hint={note} />
        <Metric icon="check" label="Exactitude des règles" value={accuracy} format={formatPercent} hint={perf ? "même test, sans le GNN" : note} />
        <Metric icon="alert" label="Alertes à haut risque" value={a?.highRiskOpen} alert hint="en attente d'une décision" />
        <Metric icon="money" label="Montant en attente" value={a?.heldAmount} hint="total des alertes ouvertes" />
      </section>

      <section className="card card--flush">
        <div className="card__head">
          <h2>Dernières transactions</h2>
          <Link to="/transactions" className="small">
            Tout voir
          </Link>
        </div>
        {!recent.data ? (
          <div className="pad">{recent.error ? <ErrorBox message={recent.error} onRetry={recent.reload} /> : <Loading />}</div>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">N°</th>
                  <th scope="col">Client → Destinataire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Risque</th>
                  <th scope="col">Statut</th>
                </tr>
              </thead>
              <tbody>
                {recent.data.map((t) => (
                  <tr key={t.txId}>
                    <th scope="row">
                      <Link to={t.isAlert ? `/alerts/${t.txId}` : `/transactions/${t.txId}`}>{t.txId}</Link>
                    </th>
                    <td>
                      {t.sourceId} → {t.targetId}
                    </td>
                    <td className="num strong">{formatAmount(t.amount)}</td>
                    <td>
                      <RiskBadge level={t.riskLevel} />
                    </td>
                    <td>
                      <StatusBadge status={t.status} />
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
