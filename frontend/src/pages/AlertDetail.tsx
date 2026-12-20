import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type AgentName, type AgentResult, type Decision } from "../api";
import { ErrorBox, Loading, StatusBadge } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useLiveEvents } from "../hooks/useLive";
import { actionLabel, dateTime, decisionLabel, mad, riskLevel, score, time } from "../format";

const AGENT_TITLES: Record<AgentName, string> = {
  fraud_detection: "Agent de détection de fraude",
  behavioral: "Agent comportemental",
  reporter: "Agent rapporteur",
};

export default function AlertDetail() {
  const { id = "" } = useParams();
  const alert = useAsync(() => api.getAlert(id), [id]);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState<Decision | null>(null);
  const [error, setError] = useState<string | null>(null);

  useLiveEvents((e) => {
    if (e.type === "alert.updated" && e.payload.id === id) void alert.reload();
  });

  if (alert.loading && !alert.data) return <Loading />;
  if (alert.error || !alert.data) return <ErrorBox message={alert.error ?? "Alerte introuvable"} onRetry={alert.reload} />;

  const a = alert.data;
  const tx = a.transaction;
  const byAgent = (name: AgentName) => a.agentResults.find((r) => r.agent === name);

  const decide = async (d: Decision) => {
    setBusy(d);
    setError(null);
    try {
      alert.setData(await api.decide(a.id, d, comment.trim() || undefined));
      setComment("");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <div className="pagehead">
        <div>
          <div className="small muted">
            <Link to="/alerts">Alertes</Link> / {tx.id}
          </div>
          <h1 className="h1--big">
            {mad(tx.amount)} · {tx.senderName} → {tx.receiverName}
          </h1>
          <div className="muted">
            {tx.type} · {tx.location} · {dateTime(tx.createdAt)} · carte •••• {tx.cardLast4} · <StatusBadge status={tx.status} />
          </div>
        </div>

        {a.status === "open" ? (
          <div className="decision">
            <label className="sr-only" htmlFor="comment">
              Commentaire
            </label>
            <input id="comment" placeholder="Commentaire (facultatif)" value={comment} onChange={(e) => setComment(e.target.value)} />
            <div className="decision__buttons">
              <button type="button" className="btn" disabled={!!busy} onClick={() => decide("approve")}>
                {busy === "approve" ? "…" : "Valider"}
              </button>
              <button type="button" className="btn" disabled={!!busy} onClick={() => decide("request_verification")}>
                {busy === "request_verification" ? "…" : "Demander une vérification"}
              </button>
              <button type="button" className="btn btn--danger" disabled={!!busy} onClick={() => decide("block")}>
                {busy === "block" ? "…" : "Bloquer"}
              </button>
            </div>
          </div>
        ) : (
          <div className="decided">
            Décision : <b>{a.decision ? decisionLabel[a.decision] : "—"}</b>
            {a.decidedAt && <span className="muted"> · {dateTime(a.decidedAt)}</span>}
          </div>
        )}
      </div>

      {error && <ErrorBox message={error} />}
      {a.report && a.status === "open" && (
        <p className="hint">
          Recommandation des agents : <b>{actionLabel[a.report.recommendedAction]}</b>
        </p>
      )}

      <div className="agents">
        <DetectionCard result={byAgent("fraud_detection")} />
        <FindingsCard result={byAgent("behavioral")} />
        <section className="card">
          <AgentHead name="reporter" result={byAgent("reporter")} />
          {a.report ? (
            <>
              <div className="label label--ok">Faits</div>
              {a.report.facts.length ? (
                <ul className="list">
                  {a.report.facts.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>
              ) : (
                <p className="muted">Aucun fait marquant.</p>
              )}
              <div className="label label--warn">Hypothèses</div>
              <ul className="list">
                {a.report.hypotheses.map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ul>
              <div className="reco">
                <b>Recommandation :</b> {a.report.recommendation}
              </div>
            </>
          ) : (
            <p className="muted">Rapport en cours de rédaction…</p>
          )}
        </section>
      </div>

      <section className="card">
        <div className="card__head">
          <h2>Déroulé</h2>
        </div>
        <ol className="steps">
          {a.timeline.map((ev, i) => (
            <li key={`${ev.at}-${i}`}>
              <div className="small muted">{time(ev.at)}</div>
              <div>{ev.label}</div>
            </li>
          ))}
          {a.status === "open" && (
            <li className="steps__now">
              <div className="small">Maintenant</div>
              <div>Votre décision</div>
            </li>
          )}
        </ol>
      </section>
    </>
  );
}

function AgentHead({ name, result }: { name: AgentName; result?: AgentResult }) {
  return (
    <div className="agent__head">
      <h2>{AGENT_TITLES[name]}</h2>
      {result?.status === "running" && <span className="small muted">en cours…</span>}
      {result?.status === "failed" && <span className="small risk--high">échec</span>}
    </div>
  );
}

function DetectionCard({ result }: { result?: AgentResult }) {
  const s = result?.score ?? null;
  return (
    <section className="card">
      <AgentHead name="fraud_detection" result={result} />
      {s === null ? (
        <p className="muted">Pas encore de score.</p>
      ) : (
        <>
          <div className="bigscore">
            <span className={`risk--${riskLevel(s)}`}>{score(s)}</span>
            <span className={`risk--${riskLevel(s)}`}>{result?.summary}</span>
          </div>
          <div className="scorebar__track scorebar__track--wide" aria-hidden="true">
            <span className={`scorebar__fill scorebar__fill--${riskLevel(s)}`} style={{ width: `${Math.round(s * 100)}%` }} />
          </div>
          <ul className="list">
            {result?.findings.map((f) => (
              <li key={f.label + f.value} className={`sev--${f.severity}`}>
                {f.value}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function FindingsCard({ result }: { result?: AgentResult }) {
  return (
    <section className="card">
      <AgentHead name="behavioral" result={result} />
      <dl className="facts">
        {result?.findings.map((f) => (
          <div key={f.label}>
            <dt>{f.label}</dt>
            <dd className={`sev--${f.severity}`}>{f.value}</dd>
          </div>
        ))}
      </dl>
      {result && <p className="small muted">{result.summary}</p>}
    </section>
  );
}
