import { api } from "../api/platform";
import { formatAmount, formatPercent, RISK_COLORS, RISK_NAMES } from "../format";
import { useAsync } from "../hooks/useAsync";
import { Bars } from "./charts";
import { Card, ErrorBox, Loading } from "./ui";

const SOURCES: Record<string, string> = {
  behavioral_analyst: "Comportement",
  compliance: "Règles de conformité",
  graph_investigator: "Modèle GNN",
};

const yes = (b: boolean) => (b ? "Oui" : "Non");

/** Résultat du modèle et des règles pour une transaction, recalculé à l'ouverture. */
export default function DetectionPanel({ txId }: { txId: number }) {
  const analysis = useAsync(() => api.analysis(txId), [txId]);
  const a = analysis.data;
  const f = a?.features;

  return (
    <Card title="Analyse de détection" aside="Calculée maintenant, sans connaître la réponse">
      {!a || !f ? (
        analysis.error ? <ErrorBox message={analysis.error} onRetry={analysis.reload} /> : <Loading />
      ) : (
        <>
          <div className="detect">
            <div>
              <h3>Résultat</h3>
              <dl className="facts">
                <div>
                  <dt>Probabilité de fraude (GNN)</dt>
                  <dd>{a.fraudProbability === null ? "GNN éteint" : formatPercent(a.fraudProbability)}</dd>
                </div>
                <div>
                  <dt>Classe de risque</dt>
                  <dd className={`risk--${a.level}`}>{RISK_NAMES[a.level]}</dd>
                </div>
                <div>
                  <dt>Score de risque</dt>
                  <dd>
                    {a.score} point{a.score > 1 && "s"}
                  </dd>
                </div>
              </dl>
            </div>
            <div>
              <h3>Ce qui augmente le risque</h3>
              {a.factors.length === 0 ? (
                <p className="muted">Aucun signal suspect trouvé.</p>
              ) : (
                <Bars
                  max={Math.max(...a.factors.map((x) => x.points))}
                  color={RISK_COLORS[a.level]}
                  rows={a.factors.map((x) => ({ name: x.reason, value: x.points, label: `+${x.points}`, title: SOURCES[x.source] ?? x.source }))}
                />
              )}
              {a.hijackReason && <p className="note">{a.hijackReason}.</p>}
            </div>
            <div>
              <h3>Valeurs utilisées</h3>
              <dl className="facts">
                <div>
                  <dt>Montant</dt>
                  <dd>{formatAmount(f.currentAmount)}</dd>
                </div>
                <div>
                  <dt>Moyenne du client</dt>
                  <dd>{f.historyTxCount ? `${formatAmount(f.averageAmount)} (écart type ${formatAmount(f.stdAmount)})` : "Client inconnu"}</dd>
                </div>
                <div>
                  <dt>Autres paiements du client</dt>
                  <dd>
                    {f.historyTxCount}, dont {f.recentTxCount} proche{f.recentTxCount > 1 && "s"}
                  </dd>
                </div>
                <div>
                  <dt>Nouveau destinataire</dt>
                  <dd>{yes(f.isNewTarget)}</dd>
                </div>
                <div>
                  <dt>Nouveau lieu</dt>
                  <dd>{yes(f.isNewLocation)}</dd>
                </div>
                <div>
                  <dt>Nouveau type</dt>
                  <dd>{yes(f.isNewType)}</dd>
                </div>
              </dl>
            </div>
          </div>
        </>
      )}
    </Card>
  );
}
