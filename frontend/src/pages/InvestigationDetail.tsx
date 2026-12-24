import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import {
  investigationsApi,
  type AuditEvent,
  type Investigation,
  type InvestigationReport,
  type InvestigationStatus,
  type RiskLevel,
} from "../api/investigations";
import { Card, ErrorBox, Loading } from "../components/ui";
import { dateTime, time } from "../format";
import { useAsync } from "../hooks/useAsync";

const POLL_MS = 2000;

const STATUS: Record<InvestigationStatus, string> = {
  running: "En cours",
  completed: "Terminée, preuves validées",
  pending: "Terminée, preuves à vérifier",
  failed: "Échec",
};

const RISK: Record<RiskLevel, string> = { low: "Faible", medium: "Moyen", high: "Élevé", critical: "Critique" };

const AGENTS: Record<string, string> = {
  supervisor: "Superviseur",
  graph_investigator: "Graphe (GNN)",
  behavioral_analyst: "Comportement",
  historical_investigator: "Historique",
  compliance: "Conformité",
  critic: "Critique",
  financial_impact: "Impact financier",
  report: "Rapport",
  workflow: "Système",
};

const ACTIONS: Record<string, string> = {
  investigation_created: "Enquête créée",
  agents_selected: "Agents choisis",
  cycle_incremented: "Nouvelle vérification lancée",
  reinvestigation_requested: "Nouvelle vérification demandée",
  investigation_validated: "Preuves validées",
  financial_impact_calculated: "Montant exposé calculé",
  report_generated: "Rapport écrit",
  investigation_completed: "Enquête terminée",
  investigation_unresolved: "Enquête terminée, preuves à vérifier",
  investigation_failed: "Échec de l'enquête",
};

const ROLES: Record<string, string> = {
  target_sender: "Expéditeur",
  target_receiver: "Destinataire",
  linked_fraud_sender: "Expéditeur d'une fraude liée",
  other_receiver: "Autre destinataire",
};

const agentName = (id: string) => AGENTS[id] ?? id;

/** Les données S-FFSD ne précisent aucune devise : on affiche seulement le nombre. */
const amount = (n: number) => n.toLocaleString("fr-FR", { maximumFractionDigits: 2 });

interface PageData {
  investigation: Investigation;
  report: InvestigationReport | null;
  audit: AuditEvent[];
}

async function load(id: string): Promise<PageData> {
  const investigation = await investigationsApi.get(id);
  const audit = await investigationsApi.audit(id);
  const done = investigation.status === "completed" || investigation.status === "pending";
  return { investigation, audit, report: done ? await investigationsApi.report(id) : null };
}

export default function InvestigationDetail() {
  const { id = "" } = useParams();
  const page = useAsync(() => load(id), [id]);
  const { reload } = page;
  const running = page.data?.investigation.status === "running";

  // Tant que l'enquête tourne, on relit son état toutes les 2 secondes.
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => void reload(), POLL_MS);
    return () => window.clearInterval(timer);
  }, [running, reload]);

  if (!page.data) return page.error ? <ErrorBox message={page.error} onRetry={reload} /> : <Loading />;

  const { investigation: inv, report, audit } = page.data;
  const tx = inv.transaction;

  return (
    <>
      <div className="pagehead">
        <div>
          <div className="small muted">
            <Link to="/investigations">Enquêtes</Link> / Transaction {tx.txId}
          </div>
          <h1 className="h1--big">
            {amount(tx.amount)} · {tx.sourceId} → {tx.targetId}
          </h1>
          <div className="muted">
            Lieu {tx.location} · Type {tx.txType} · Enquête du {dateTime(inv.createdAt)} · {STATUS[inv.status]}
          </div>
        </div>
        {report && (
          <dl className="kpis">
            <div>
              <dt>Risque</dt>
              <dd className={`risk risk--${report.riskLevel}`}>{RISK[report.riskLevel]}</dd>
            </div>
            <div>
              <dt>Points de risque</dt>
              <dd>{report.riskScore}</dd>
            </div>
            <div>
              <dt>Argent exposé</dt>
              <dd>{amount(report.financialImpact.totalExposedAmount)}</dd>
            </div>
          </dl>
        )}
      </div>

      {page.error && <ErrorBox message={`Mise à jour impossible : ${page.error}`} onRetry={reload} />}
      {inv.status === "failed" && <ErrorBox message={`L'enquête a échoué. ${inv.error ?? ""}`} />}
      {running && <Progress inv={inv} />}
      {report && <Report report={report} />}

      <Card title="Journal de l'enquête">
        <div className="tablewrap">
          <table className="table table--compact">
            <tbody>
              {audit.map((e) => (
                <tr key={e.eventId}>
                  <td className="muted">{time(e.createdAt)}</td>
                  <th scope="row">{agentName(e.actor)}</th>
                  <td>{ACTIONS[e.action] ?? e.action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}

function Progress({ inv }: { inv: Investigation }) {
  const steps = inv.selectedAgents.length ? [...inv.selectedAgents, "financial_impact"] : [];
  return (
    <Card title="Les agents travaillent…" aside="Cela peut prendre plusieurs minutes">
      {steps.length === 0 ? (
        <p className="muted">Le superviseur choisit les agents.</p>
      ) : (
        <ol className="steps">
          {steps.map((a) => {
            const done = inv.finishedAgents.includes(a);
            return (
              <li key={a} className={done ? "steps__done" : "steps__todo"}>
                {agentName(a)}
                <div className="small">{done ? "Terminé" : "En attente"}</div>
              </li>
            );
          })}
        </ol>
      )}
    </Card>
  );
}

function Report({ report }: { report: InvestigationReport }) {
  const impact = report.financialImpact;
  return (
    <>
      <Card title="Résumé" aside={report.verified ? "Preuves validées par le critique" : "Preuves non validées par le critique"}>
        <p className="summary">{report.summary}</p>
      </Card>

      <div className="cols2">
        <Card title="Actions conseillées">
          <ul className="list">
            {report.nextSteps.map((s) => (
              <li key={s}>{s}</li>
            ))}
          </ul>
        </Card>
        <Card title="Pourquoi ce niveau de risque ?">
          {report.riskFactors.length === 0 ? (
            <p className="muted">Aucun facteur de risque détecté.</p>
          ) : (
            <ul className="list">
              {report.riskFactors.map((f) => (
                <li key={f.reason}>
                  {f.reason} <b>(+{f.points})</b>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Ce que chaque agent a trouvé">
          <ul className="list">
            {report.findings.map((f) => (
              <li key={f.agent}>
                <b>{agentName(f.agent)} :</b> {f.summary}
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Points non vérifiés">
          {report.openQuestions.length === 0 ? (
            <p className="muted">Aucun.</p>
          ) : (
            <ul className="list">
              {report.openQuestions.map((q) => (
                <li key={q}>{q}</li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Argent exposé" aside={`${impact.affectedAccountCount} compte(s), ${impact.relatedFlowCount} transaction(s) liée(s)`}>
        <dl className="facts">
          <div>
            <dt>Cette transaction</dt>
            <dd>{amount(impact.breakdown.targetTransaction)}</dd>
          </div>
          <div>
            <dt>Autres transactions récentes de l'expéditeur</dt>
            <dd>{amount(impact.breakdown.senderOtherTransactions)}</dd>
          </div>
          <div>
            <dt>Fraudes confirmées vers le même destinataire</dt>
            <dd>{amount(impact.breakdown.confirmedFraudToSameReceiver)}</dd>
          </div>
        </dl>
        <div className="tablewrap">
          <table className="table table--compact">
            <thead>
              <tr>
                <th scope="col">Compte</th>
                <th scope="col">Rôle</th>
                <th scope="col" className="num">Envoyé</th>
                <th scope="col" className="num">Reçu</th>
                <th scope="col" className="num">Transactions</th>
              </tr>
            </thead>
            <tbody>
              {impact.affectedAccounts.map((a) => (
                <tr key={a.accountId}>
                  <th scope="row">{a.accountId}</th>
                  <td>{ROLES[a.role] ?? a.role}</td>
                  <td className="num">{amount(a.amountSent)}</td>
                  <td className="num">{amount(a.amountReceived)}</td>
                  <td className="num">{a.txCount}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
