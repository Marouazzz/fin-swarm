import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type Payment, type PaymentCreate, type SenderProfile } from "../api/platform";
import { Card, ErrorBox, Loading } from "../components/ui";
import { formatAmount } from "../format";
import { useAsync } from "../hooks/useAsync";

const usual = (p: SenderProfile): PaymentCreate => ({
  sourceId: p.accountId,
  targetId: p.usualTarget,
  amount: p.averageAmount,
  location: p.usualLocation,
  txType: p.usualType,
});

/** Joue le rôle du client de la banque, car aucune vraie application de paiement n'est reliée au site. */
export default function Simulator() {
  const options = useAsync(() => api.simulator());
  const [sender, setSender] = useState("");
  const current = sender || options.data?.senders[0] || "";
  const profile = useAsync(async () => (current ? api.profile(current) : null), [current]);
  const [form, setForm] = useState<PaymentCreate | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Payment | null>(null);

  const p = profile.data;
  const o = options.data;

  // Un nouveau client : on propose son paiement habituel.
  useEffect(() => {
    if (p) setForm(usual(p));
  }, [p]);

  if (options.error) return <ErrorBox message={options.error} onRetry={options.reload} />;
  if (!o || !p || !form) return profile.error ? <ErrorBox message={profile.error} onRetry={profile.reload} /> : <Loading />;

  const scenarios: Array<{ label: string; change: Partial<PaymentCreate> }> = [
    { label: "Paiement habituel", change: {} },
    {
      label: "Compte piraté",
      change: {
        amount: Math.round(p.averageAmount * 5),
        targetId: p.newTarget,
        location: p.newLocation,
        txType: p.newType,
      },
    },
    { label: "Montant énorme", change: { amount: 25000 } },
    { label: "Destinataire interdit", change: { targetId: o.restrictedTarget } },
  ];

  const set = (change: Partial<PaymentCreate>) => setForm({ ...form, ...change });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.createPayment(form));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const select = (label: string, key: "targetId" | "location" | "txType", list: string[]) => (
    <label>
      {label}
      <select value={form[key]} onChange={(e) => set({ [key]: e.target.value })}>
        {[...new Set([form[key], ...list])].map((v) => (
          <option key={v}>{v}</option>
        ))}
      </select>
    </label>
  );

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Simulateur</h1>
          <p className="muted">Vous jouez le client de la banque : envoyez un paiement et voyez comment la plateforme réagit.</p>
        </div>
      </div>

      <div className="cols2">
        <Card title="Nouveau paiement">
          <form className="form" onSubmit={submit}>
            <div className="chips">
              {scenarios.map((s) => (
                <button
                  key={s.label}
                  type="button"
                  className="chip"
                  onClick={() => {
                    setForm({ ...usual(p), ...s.change });
                    setResult(null);
                  }}
                >
                  {s.label}
                </button>
              ))}
            </div>
            <div className="grid2">
              <label>
                Client
                <select value={current} onChange={(e) => setSender(e.target.value)}>
                  {o.senders.map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              {select("Destinataire", "targetId", [...o.targets, o.restrictedTarget])}
              <label>
                Montant
                <input type="number" min={0.01} step={0.01} required value={form.amount || ""} onChange={(e) => set({ amount: Number(e.target.value) })} />
              </label>
              {select("Lieu", "location", o.locations)}
              {select("Type", "txType", o.types)}
            </div>
            <button type="submit" className="btn btn--primary btn--block" disabled={busy}>
              {busy ? "Contrôle en cours…" : "Envoyer le paiement"}
            </button>
          </form>
        </Card>

        <Card title={`Habitudes du client ${p.accountId}`} aside={`${p.txCount} paiements connus`}>
          <dl className="facts">
            <div>
              <dt>Montant moyen</dt>
              <dd>{formatAmount(p.averageAmount)}</dd>
            </div>
            <div>
              <dt>Destinataire habituel</dt>
              <dd>{p.usualTarget}</dd>
            </div>
            <div>
              <dt>Lieu habituel</dt>
              <dd>{p.usualLocation}</dd>
            </div>
            <div>
              <dt>Type habituel</dt>
              <dd>{p.usualType}</dd>
            </div>
          </dl>
        </Card>
      </div>

      {error && <ErrorBox message={error} />}
      {result && (
        <Card
          className={`outcome outcome--${result.status}`}
          title={result.status === "approved" ? `Paiement ${result.txId} accepté automatiquement` : `Paiement ${result.txId} mis en attente`}
        >
          {result.reasons.length > 0 && (
            <ul className="list">
              {result.reasons.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          )}
          {result.status === "approved" ? (
            <p className="muted">Pas assez de signaux suspects : le client n'attend pas.</p>
          ) : (
            <p>
              Les agents commencent leur enquête. <Link to={`/alerts/${result.txId}`}>Ouvrir l'alerte</Link>
            </p>
          )}
        </Card>
      )}
    </>
  );
}
