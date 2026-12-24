import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { investigationsApi } from "../api/investigations";
import { api } from "../api/platform";
import DetectionPanel from "../components/DetectionPanel";
import InvestigationPanel from "../components/InvestigationPanel";
import { Card, ErrorBox, Loading, PageHead, RiskBadge, StatusBadge } from "../components/ui";
import { dateTime, formatAmount } from "../format";
import { useAsync } from "../hooks/useAsync";

/** Fiche d'une transaction : informations, analyse, et enquête complète si on la demande. */
export default function TransactionDetail() {
  const { id = "" } = useParams();
  const transaction = useAsync(() => api.transaction(id), [id]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const t = transaction.data;

  if (!t) return transaction.error ? <ErrorBox message={transaction.error} onRetry={transaction.reload} /> : <Loading />;

  const investigate = async () => {
    setBusy(true);
    setError(null);
    try {
      const { investigationId } = await investigationsApi.start(t.txId);
      navigate(`/investigations/${investigationId}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <>
      <PageHead
        back={
          <>
            <Link to="/transactions">Transactions</Link> / {t.txId}
          </>
        }
        title={`${formatAmount(t.amount)} · ${t.sourceId} → ${t.targetId}`}
        text={
          <>
            Lieu {t.location} · Type {t.txType} · {t.createdAt ? dateTime(t.createdAt) : `Instant ${t.timeStep} du jeu de données`}
          </>
        }
      >
        {t.isAlert ? (
          <Link to={`/alerts/${t.txId}`} className="btn btn--primary">
            Ouvrir l'alerte
          </Link>
        ) : (
          <button type="button" className="btn btn--primary" disabled={busy || t.investigationStatus === "running"} onClick={investigate}>
            {busy ? "Lancement…" : t.investigationStatus === "running" ? "Enquête en cours…" : t.investigationId ? "Refaire l'enquête" : "Lancer l'enquête complète"}
          </button>
        )}
      </PageHead>
      {error && <ErrorBox message={error} />}

      <DetectionPanel txId={t.txId} />

      <Card title="Suivi">
        <dl className="facts">
          <div>
            <dt>Statut du paiement</dt>
            <dd>
              <StatusBadge status={t.status} />
            </dd>
          </div>
          <div>
            <dt>Risque après l'enquête des agents</dt>
            <dd>{t.investigatedLevel ? <RiskBadge level={t.investigatedLevel} /> : <span className="muted">Pas encore d'enquête</span>}</dd>
          </div>
        </dl>
      </Card>
      {!t.isAlert && t.investigationId && <InvestigationPanel id={t.investigationId} />}
    </>
  );
}
