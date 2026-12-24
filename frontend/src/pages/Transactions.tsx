import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type PaymentStatus, type RiskFilter } from "../api/platform";
import { ErrorBox, Loading, PageHead, RiskBadge, StatusBadge } from "../components/ui";
import { dateTime, formatAmount, formatPercent, STATUS_NAMES } from "../format";
import { useAsync } from "../hooks/useAsync";

const PAGE = 25;
const STATUSES: Array<PaymentStatus | "all"> = ["all", "approved", "to_review", "waiting_client", "blocked"];
const RISKS: Array<{ value: RiskFilter; label: string }> = [
  { value: "all", label: "Tous les risques" },
  { value: "low", label: "Risque faible" },
  { value: "medium", label: "Risque moyen" },
  { value: "high", label: "Risque élevé ou critique" },
];

/** Toutes les transactions de la base, page par page. */
export default function Transactions() {
  const [status, setStatus] = useState<PaymentStatus | "all">("all");
  const [risk, setRisk] = useState<RiskFilter>("all");
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  // Une page commence juste avant le dernier numéro de la page précédente.
  const [starts, setStarts] = useState<number[]>([]);
  const before = starts[starts.length - 1];
  // Une ligne de plus que la page, pour savoir s'il y a une suite.
  const list = useAsync(() => api.transactions({ search, status, risk, before, limit: PAGE + 1 }), [search, status, risk, before]);
  const rows = (list.data ?? []).slice(0, PAGE);
  const hasNext = (list.data?.length ?? 0) > PAGE;

  return (
    <>
      <PageHead title="Transactions" text="Toutes les transactions de la base, les plus récentes d'abord." />
      <section className="card card--flush">
        <div className="toolbar">
          <div className="tabs" role="group" aria-label="Filtrer par statut">
            {STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                aria-pressed={status === s}
                className={`tab${status === s ? " tab--active" : ""}`}
                onClick={() => {
                  setStatus(s);
                  setStarts([]);
                }}
              >
                {s === "all" ? "Toutes" : STATUS_NAMES[s]}
              </button>
            ))}
          </div>
          <form
            className="filters"
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              setSearch(text.trim());
              setStarts([]);
            }}
          >
            <select
              aria-label="Filtrer par risque"
              value={risk}
              onChange={(e) => {
                setRisk(e.target.value as RiskFilter);
                setStarts([]);
              }}
            >
              {RISKS.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
            <input type="search" aria-label="Rechercher" placeholder="N° (698) ou compte (S10483)" value={text} onChange={(e) => setText(e.target.value)} />
            <button type="submit" className="btn">
              Rechercher
            </button>
          </form>
        </div>
        {list.error ? (
          <div className="pad">
            <ErrorBox message={list.error} onRetry={list.reload} />
          </div>
        ) : list.loading ? (
          <div className="pad">
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <p className="empty">Aucune transaction trouvée avec ces filtres.</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">N°</th>
                  <th scope="col">Moment</th>
                  <th scope="col">Client → Destinataire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Type</th>
                  <th scope="col" className="num">Score</th>
                  <th scope="col" className="num">Probabilité (GNN)</th>
                  <th scope="col">Risque</th>
                  <th scope="col">Statut</th>
                  <th scope="col" className="num">Fiche</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.txId}>
                    <th scope="row">{t.txId}</th>
                    <td>{t.createdAt ? dateTime(t.createdAt) : <span className="muted">Instant {t.timeStep}</span>}</td>
                    <td>
                      {t.sourceId} → {t.targetId}
                    </td>
                    <td className="num strong">{formatAmount(t.amount)}</td>
                    <td>{t.txType}</td>
                    <td className="num">{t.score ?? "—"}</td>
                    <td className="num">{t.fraudProbability === null ? "—" : formatPercent(t.fraudProbability)}</td>
                    <td>
                      <RiskBadge level={t.riskLevel} />
                    </td>
                    <td>
                      <StatusBadge status={t.status} />
                    </td>
                    <td className="num">
                      <Link to={t.isAlert ? `/alerts/${t.txId}` : `/transactions/${t.txId}`} className="strong">
                        {t.isAlert ? "Ouvrir l'alerte" : "Analyser"}
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="pager">
          <button type="button" className="btn" disabled={list.loading || starts.length === 0} onClick={() => setStarts(starts.slice(0, -1))}>
            Précédent
          </button>
          <span className="muted small">Page {starts.length + 1}</span>
          <button type="button" className="btn" disabled={list.loading || !hasNext} onClick={() => setStarts([...starts, rows[PAGE - 1].txId])}>
            Suivant
          </button>
        </div>
      </section>
    </>
  );
}
