import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { investigationsApi } from "../api/investigations";
import { api, type Payment, type PaymentStatus } from "../api/platform";
import { ErrorBox, Loading, StatusBadge } from "../components/ui";
import { formatAmount, STATUS_NAMES } from "../format";
import { useAsync } from "../hooks/useAsync";

const PAGE = 50;
const STATUSES: Array<PaymentStatus | "all"> = ["all", "approved", "to_review", "waiting_client", "blocked"];

/** Toutes les transactions de la base. L'analyste peut enquêter sur n'importe laquelle. */
export default function Transactions() {
  const [status, setStatus] = useState<PaymentStatus | "all">("all");
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const first = useAsync(() => api.transactions({ search, status, limit: PAGE }), [search, status]);
  const [older, setOlder] = useState<Payment[]>([]);
  const [end, setEnd] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    setOlder([]);
    setEnd(false);
  }, [search, status]);

  const rows = [...(first.data ?? []), ...older];

  const act = async (action: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const more = () =>
    act(async () => {
      const next = await api.transactions({ search, status, limit: PAGE, before: rows[rows.length - 1].txId });
      setOlder((list) => [...list, ...next]);
      setEnd(next.length < PAGE);
    });
  const investigate = (txId: number) =>
    act(async () => {
      const { investigationId } = await investigationsApi.start(txId);
      navigate(`/investigations/${investigationId}`);
    });

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Transactions</h1>
          <p className="muted">Toutes les transactions de la base, les plus récentes d'abord.</p>
        </div>
      </div>
      {error && <ErrorBox message={error} />}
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
                {s === "all" ? "Toutes" : STATUS_NAMES[s]}
              </button>
            ))}
          </div>
          <form
            className="search"
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              setSearch(text.trim());
            }}
          >
            <input aria-label="Rechercher" placeholder="N° (698) ou compte (S10483) + Entrée" value={text} onChange={(e) => setText(e.target.value)} />
          </form>
        </div>
        {first.error ? (
          <div className="pad">
            <ErrorBox message={first.error} onRetry={first.reload} />
          </div>
        ) : first.loading ? (
          <div className="pad">
            <Loading />
          </div>
        ) : rows.length === 0 ? (
          <p className="empty">Aucune transaction trouvée.</p>
        ) : (
          <div className="tablewrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">N°</th>
                  <th scope="col">Client → Destinataire</th>
                  <th scope="col" className="num">Montant</th>
                  <th scope="col">Lieu</th>
                  <th scope="col">Type</th>
                  <th scope="col">Statut</th>
                  <th scope="col" className="num">Action</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.txId}>
                    <th scope="row">{t.txId}</th>
                    <td>
                      {t.sourceId} → {t.targetId}
                    </td>
                    <td className="num strong">{formatAmount(t.amount)}</td>
                    <td>{t.location}</td>
                    <td>{t.txType}</td>
                    <td>
                      <StatusBadge status={t.status} />
                    </td>
                    <td className="num">
                      {t.isAlert ? (
                        <Link to={`/alerts/${t.txId}`} className="strong">
                          Ouvrir l'alerte
                        </Link>
                      ) : (
                        <button type="button" className="linkbtn" disabled={busy} onClick={() => investigate(t.txId)}>
                          Enquêter
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!first.loading && !end && rows.length >= PAGE && (
          <div className="more">
            <button type="button" className="btn" disabled={busy} onClick={more}>
              Voir plus
            </button>
          </div>
        )}
      </section>
    </>
  );
}
