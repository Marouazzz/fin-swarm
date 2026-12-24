import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import type { RiskLevel } from "../api/investigations";
import { useAnalyst } from "../analyst";
import { api, type AlertDetail as Alert, type Decision } from "../api/platform";
import DetectionPanel from "../components/DetectionPanel";
import InvestigationPanel from "../components/InvestigationPanel";
import { Card, Confirm, ErrorBox, Loading, PageHead, StatusBadge } from "../components/ui";
import { dateTime, DECISION_NAMES, formatAmount } from "../format";
import { useAsync } from "../hooks/useAsync";
import { usePolling } from "../hooks/usePolling";

/** Décision suggérée selon le risque. L'analyste reste libre de choisir. */
const SUGGESTION: Record<RiskLevel, string> = {
  low: "Valider",
  medium: "Vérifier avec le client",
  high: "Bloquer",
  critical: "Bloquer",
};

/** Dossier d'une alerte : ce qui est suspect, le rapport des agents, et la décision. */
export default function AlertDetail() {
  const { id = "" } = useParams();
  const alert = useAsync(() => api.alert(id), [id]);
  const [comment, setComment] = useState("");
  const [confirming, setConfirming] = useState<"approve" | "block" | null>(null);
  const analyst = useAnalyst();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const a = alert.data;
  const open = a?.status === "to_review" || a?.status === "waiting_client";
  usePolling(alert.reload, 3000, open && !busy);

  if (!a) return alert.error ? <ErrorBox message={alert.error} onRetry={alert.reload} /> : <Loading />;

  const run = async (action: () => Promise<Alert>) => {
    setBusy(true);
    setError(null);
    try {
      alert.setData(await action());
      setComment("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const decide = (d: Decision) => run(() => api.decide(a.txId, d, comment, analyst));

  return (
    <>
      <PageHead
        back={
          <>
            <Link to="/alerts">Alertes</Link> / Paiement {a.txId}
          </>
        }
        title={`${formatAmount(a.amount)} · ${a.sourceId} → ${a.targetId}`}
        text={
          <>
            Lieu {a.location} · Type {a.txType} · {a.createdAt && dateTime(a.createdAt)} · <StatusBadge status={a.status} />
          </>
        }
      >
        {open && (
          <div className="decision">
            <label className="sr-only" htmlFor="comment">
              Commentaire
            </label>
            <input id="comment" maxLength={1000} placeholder="Raison de la décision (facultatif)" value={comment} onChange={(e) => setComment(e.target.value)} />
            <div className="decision__buttons">
              <button type="button" className="btn" disabled={busy} onClick={() => setConfirming("approve")}>
                Valider
              </button>
              {a.status === "to_review" && (
                <button type="button" className="btn" disabled={busy} onClick={() => decide("request_verification")}>
                  Vérifier avec le client
                </button>
              )}
              <button type="button" className="btn btn--danger" disabled={busy} onClick={() => setConfirming("block")}>
                Bloquer
              </button>
            </div>
            <p className="hint">
              {a.investigatedLevel ? (
                <>
                  Suggestion des agents : <b>{SUGGESTION[a.investigatedLevel]}</b>
                </>
              ) : (
                "Conseil : attendez le rapport des agents avant de décider."
              )}
            </p>
          </div>
        )}
      </PageHead>
      {confirming && (
        <Confirm
          title={confirming === "block" ? "Bloquer ce paiement ?" : "Valider ce paiement ?"}
          text={
            confirming === "block"
              ? "Le paiement sera refusé et classé comme fraude. Cette décision est définitive."
              : "Le paiement sera accepté et classé comme fausse alerte. Cette décision est définitive."
          }
          action={confirming === "block" ? "Bloquer" : "Valider"}
          danger={confirming === "block"}
          onClose={() => setConfirming(null)}
          onConfirm={() => {
            setConfirming(null);
            void decide(confirming);
          }}
        />
      )}

      {(error ?? alert.error) && <ErrorBox message={(error ?? alert.error)!} />}
      {a.status === "waiting_client" && (
        <Card title="En attente du client">
          <p>Contactez le client {a.sourceId}. S'il confirme le paiement, validez. S'il ne le reconnaît pas, bloquez.</p>
        </Card>
      )}

      <div className="cols2">
        <Card title="Pourquoi ce paiement est en attente" aside="Contrôle automatique">
          <ul className="list">
            {a.reasons.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
        </Card>
        <Card title={`Habitudes du client ${a.sourceId}`}>
          <dl className="facts">
            <div>
              <dt>Paiements avant celui-ci</dt>
              <dd>{a.senderTxCount}</dd>
            </div>
            <div>
              <dt>Montant moyen</dt>
              <dd>{a.senderAverageAmount === null ? "—" : formatAmount(a.senderAverageAmount)}</dd>
            </div>
            <div>
              <dt>Ce paiement</dt>
              <dd>{formatAmount(a.amount)}</dd>
            </div>
          </dl>
        </Card>
      </div>

      <DetectionPanel txId={a.txId} />

      {a.history.length > 0 && (
        <Card title="Décisions de l'analyste">
          <ul className="list">
            {a.history.map((h) => (
              <li key={h.at}>
                {dateTime(h.at)} · <b>{DECISION_NAMES[h.decision]}</b>
                {h.analyst && ` par ${h.analyst}`}
                {h.comment && ` : ${h.comment}`}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {a.investigationId ? (
        <>
          {open && a.investigationStatus === "failed" && (
            <div>
              <button type="button" className="btn btn--primary" disabled={busy} onClick={() => run(() => api.investigateAgain(a.txId))}>
                Relancer l'enquête
              </button>
            </div>
          )}
          <InvestigationPanel key={a.investigationId} id={a.investigationId} refresh={a.history.length} />
        </>
      ) : (
        <Card title="Enquête des agents">
          <p className="muted">
            {open ? "En file d'attente. Elle démarre toute seule, une enquête à la fois." : "La décision a été prise avant l'enquête."}
          </p>
        </Card>
      )}
    </>
  );
}
