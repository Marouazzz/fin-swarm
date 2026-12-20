import { useState } from "react";
import { api, type TransactionStatus } from "../api";
import { ErrorBox, Loading, ScoreBar, StatusBadge } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useLiveEvents } from "../hooks/useLive";
import { dateTime, mad, statusLabel } from "../format";

const STATUSES: Array<TransactionStatus | "all"> = ["all", "approved", "pending_review", "blocked"];

export default function Transactions() {
  const tx = useAsync(() => api.listTransactions(200));
  const [status, setStatus] = useState<TransactionStatus | "all">("all");

  useLiveEvents((e) => {
    if (e.type === "transaction.created" || e.type === "transaction.updated") void tx.reload();
  });

  const rows = (tx.data ?? []).filter((t) => status === "all" || t.status === status);

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Transactions</h1>
          <p className="muted">Toutes les transactions enregistrées, avec leur score de fraude.</p>
        </div>
      </div>
      <section className="card card--flush">
        <div className="toolbar">
          <div className="tabs" role="tablist" aria-label="Filtrer par statut">
            {STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                role="tab"
                aria-selected={status === s}
                className={`tab${status === s ? " tab--active" : ""}`}
                onClick={() => setStatus(s)}
              >
                {s === "all" ? "Toutes" : statusLabel[s]}
              </button>
            ))}
          </div>
          <span className="small muted">{rows.length} transaction(s)</span>
        </div>
        {tx.loading && !tx.data ? (
          <div className="pad">
            <Loading />
          </div>
        ) : tx.error ? (
          <div className="pad">
            <ErrorBox message={tx.error} onRetry={tx.reload} />
          </div>
        ) : rows.length === 0 ? (
          <p className="empty">Aucune transaction.</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">Date</th>
                  <th scope="col">ID</th>
                  <th scope="col">Émetteur → Bénéficiaire</th>
                  <th scope="col">Type</th>
                  <th scope="col">Lieu</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Score</th>
                  <th scope="col">Statut</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id}>
                    <td>{dateTime(t.createdAt)}</td>
                    <th scope="row">{t.id}</th>
                    <td>
                      {t.senderName} → {t.receiverName}
                    </td>
                    <td>{t.type}</td>
                    <td>{t.location}</td>
                    <td className="num strong">{mad(t.amount)}</td>
                    <td>
                      <ScoreBar value={t.fraudScore} />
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
