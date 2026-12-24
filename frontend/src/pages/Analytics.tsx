import { api } from "../api/platform";
import { Bars, LineChart } from "../components/charts";
import { Card, ErrorBox, Loading, PageHead } from "../components/ui";
import { formatAmount, formatPercent } from "../format";
import { useAsync } from "../hooks/useAsync";
import { usePerformance } from "../hooks/usePerformance";

const share = (x: { fraud: number; legitimate: number }) => x.fraud / (x.fraud + x.legitimate || 1);

/** Trois questions d'expert : la fraude augmente-t-elle, où se trouve-t-elle, et les règles la voient-elles ? */
export default function Analytics() {
  const analytics = useAsync(() => api.analytics());
  const a = analytics.data;

  if (!a) return analytics.error ? <ErrorBox message={analytics.error} onRetry={analytics.reload} /> : <Loading />;

  const types = [...a.types].sort((x, y) => share(y) - share(x));

  return (
    <>
      <PageHead title="Analyses" text={`Calculées sur les ${formatAmount(a.fraud + a.legitimate)} transactions dont le résultat est connu.`} />
      {analytics.error && <ErrorBox message={analytics.error} onRetry={analytics.reload} />}

      <Quality />

      <div className="cols2">
        <Card title="Part de fraude dans le temps">
          <LineChart
            label="Part de fraude par période"
            format={formatPercent}
            ends={["Début des données", "Maintenant"]}
            points={a.periods.map((p, i) => ({
              name: `Période ${i + 1}`,
              value: share(p),
              tip: (
                <>
                  <b>{formatPercent(share(p))} de fraude</b>
                  {p.fraud} sur {p.fraud + p.legitimate}, période {i + 1}
                </>
              ),
            }))}
          />
          <p className="hint">Le jeu de données n'a pas de dates : il est découpé en {a.periods.length} périodes égales.</p>
        </Card>
        <Card title="Part de fraude par type" aside={`Les ${types.length} types les plus fréquents`}>
          <Bars
            max={1}
            rows={types.map((t) => ({
              name: t.txType,
              value: share(t),
              label: formatPercent(share(t)),
              title: `${formatAmount(t.fraud)} fraudes sur ${formatAmount(t.fraud + t.legitimate)}`,
            }))}
          />
        </Card>
      </div>
    </>
  );
}

function Quality() {
  const { perf, error, reload, detection, precision, accuracy, note } = usePerformance();
  const rows = perf && [
    { name: "Fraudes détectées", value: detection, text: `${perf.truePositive} trouvées, ${perf.falseNegative} manquées` },
    { name: "Alertes justifiées", value: precision, text: `${perf.truePositive} vraies fraudes, ${perf.falsePositive} fausses alertes` },
    { name: "Exactitude", value: accuracy, text: "Élevée surtout parce que la plupart des paiements sont légitimes" },
  ];
  return (
    <Card title="Qualité des règles" aside={`${note}${perf ? ", sans le GNN" : ""}`}>
      {error ? (
        <ErrorBox message={error} onRetry={reload} />
      ) : !rows ? (
        <Loading />
      ) : (
        <dl className="kpis quality">
          {rows.map((r) => (
            <div key={r.name}>
              <dt>{r.name}</dt>
              <dd>{r.value === null ? "—" : formatPercent(r.value)}</dd>
              <dd className="hint">{r.text}</dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  );
}
