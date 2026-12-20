import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, resetDemo, type Client, type Transaction, type TransactionCreate } from "../api";
import { Card, ErrorBox, Loading, StatusBadge } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useLiveEvents } from "../hooks/useLive";
import { mad, time } from "../format";

const TYPES = ["Virement", "Paiement carte", "Retrait"];
const LOCATIONS = ["Casablanca", "Rabat", "Marrakech", "Tanger", "Fès", "Agadir"];
const NO_SIGNALS = { phoneChanged: false, newDevice: false, passwordChanged: false };

const pick = <T,>(xs: T[]) => xs[Math.floor(Math.random() * xs.length)];

export default function Simulator() {
  const clients = useAsync(() => api.listClients());
  const feed = useAsync(() => api.listTransactions(30));
  const [form, setForm] = useState<TransactionCreate>({
    senderId: "C001",
    receiverId: "C002",
    amount: 500,
    type: "Virement",
    location: "Casablanca",
    signals: { ...NO_SIGNALS },
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [auto, setAuto] = useState(false);
  const autoRef = useRef<number>();

  useLiveEvents((e) => {
    if (e.type === "transaction.created" || e.type === "transaction.updated") {
      feed.setData((list) => {
        const current = list ?? [];
        const others = current.filter((t) => t.id !== e.payload.id);
        return [e.payload, ...others].sort((a, b) => b.createdAt.localeCompare(a.createdAt)).slice(0, 30);
      });
      if (e.type === "transaction.updated") void clients.reload(); // les soldes changent
    }
  });

  const send = async (input: TransactionCreate) => {
    setError(null);
    try {
      await api.createTransaction(input);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const onSubmit = async (ev: FormEvent) => {
    ev.preventDefault();
    setBusy(true);
    await send(form);
    setBusy(false);
  };

  const list: Client[] = clients.data ?? [];

  const randomNormal = (): TransactionCreate => {
    const s = pick(list);
    const r = pick(list.filter((c) => c.id !== s.id));
    return { senderId: s.id, receiverId: r.id, amount: Math.round(50 + Math.random() * 900), type: pick(TYPES), location: pick(LOCATIONS), signals: { ...NO_SIGNALS } };
  };

  const scenarios: Array<{ label: string; run: () => Promise<void> }> = [
    { label: "Normal", run: () => send(randomNormal()) },
    {
      label: "Montant inhabituel",
      run: () => send({ senderId: "C005", receiverId: "C006", amount: 5600, type: "Virement", location: "Casablanca", signals: { ...NO_SIGNALS } }),
    },
    {
      label: "Rafale (5 en 10 min)",
      run: async () => {
        for (let i = 0; i < 5; i++) {
          await send({ senderId: "C007", receiverId: "C008", amount: 950, type: "Paiement carte", location: "Tanger", signals: { ...NO_SIGNALS } });
          await new Promise((r) => setTimeout(r, 250));
        }
      },
    },
    {
      label: "SIM swap",
      run: () =>
        send({ senderId: "C001", receiverId: "C002", amount: 18500, type: "Virement", location: "Casablanca", signals: { phoneChanged: true, newDevice: true, passwordChanged: false } }),
    },
  ];

  useEffect(() => {
    if (!auto || list.length < 2) return;
    autoRef.current = window.setInterval(() => {
      const tx = randomNormal();
      if (Math.random() < 0.1) tx.amount = Math.round(3000 + Math.random() * 9000); // parfois suspect
      void send(tx);
    }, 3000);
    return () => window.clearInterval(autoRef.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auto, list.length]);

  const set = <K extends keyof TransactionCreate>(k: K, v: TransactionCreate[K]) =>
    setForm((f) => {
      const next = { ...f, [k]: v };
      // L'émetteur et le bénéficiaire doivent rester différents.
      if (k === "senderId" && next.receiverId === v) next.receiverId = list.find((c) => c.id !== v)?.id ?? "";
      return next;
    });
  const setSignal = (k: keyof TransactionCreate["signals"], v: boolean) => setForm((f) => ({ ...f, signals: { ...f.signals, [k]: v } }));
  const sender = list.find((c) => c.id === form.senderId);

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Simulateur de transactions</h1>
          <p className="muted">
            Chaque envoi crée une ligne dans la table <code>transactions</code>, puis les agents l'analysent.
          </p>
        </div>
        {resetDemo && (
          <button
            type="button"
            className="btn btn--ghost"
            onClick={async () => {
              await resetDemo?.();
              window.location.reload();
            }}
          >
            Réinitialiser la démo
          </button>
        )}
      </div>

      {error && <ErrorBox message={error} />}

      <div className="sim">
        <Card title="Clients" aside="table clients" className="sim__clients">
          {clients.loading && !clients.data ? (
            <Loading />
          ) : clients.error ? (
            <ErrorBox message={clients.error} onRetry={clients.reload} />
          ) : (
            <ul className="clientlist">
              {list.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    className={`clientlist__item${c.id === form.senderId ? " clientlist__item--active" : ""}`}
                    onClick={() => set("senderId", c.id)}
                  >
                    <span>{c.name}</span>
                    <span className="muted">{mad(c.balance)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Nouvelle transaction" className="sim__form">
          <form className="form" onSubmit={onSubmit}>
            <div className="grid2">
              <label>
                Émetteur
                <select value={form.senderId} onChange={(e) => set("senderId", e.target.value)}>
                  {list.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Bénéficiaire
                <select value={form.receiverId} onChange={(e) => set("receiverId", e.target.value)}>
                  {list.map((c) => (
                    <option key={c.id} value={c.id} disabled={c.id === form.senderId}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Montant (MAD)
                <input type="number" min={1} step="0.01" required value={form.amount} onChange={(e) => set("amount", Number(e.target.value))} />
              </label>
              <label>
                Type
                <select value={form.type} onChange={(e) => set("type", e.target.value)}>
                  {TYPES.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </label>
              <label>
                Carte
                <input value={sender ? `•••• ${sender.cardLast4} · ${sender.cardExpiry}` : ""} readOnly />
              </label>
              <label>
                Lieu
                <select value={form.location} onChange={(e) => set("location", e.target.value)}>
                  {LOCATIONS.map((l) => (
                    <option key={l}>{l}</option>
                  ))}
                </select>
              </label>
            </div>

            <fieldset className="signals">
              <legend>Signaux de sécurité du compte</legend>
              <label className="check">
                <input type="checkbox" checked={form.signals.phoneChanged} onChange={(e) => setSignal("phoneChanged", e.target.checked)} />
                Téléphone modifié récemment
              </label>
              <label className="check">
                <input type="checkbox" checked={form.signals.newDevice} onChange={(e) => setSignal("newDevice", e.target.checked)} />
                Nouvel appareil
              </label>
              <label className="check">
                <input type="checkbox" checked={form.signals.passwordChanged} onChange={(e) => setSignal("passwordChanged", e.target.checked)} />
                Mot de passe modifié
              </label>
            </fieldset>

            <button type="submit" className="btn btn--primary btn--block" disabled={busy || form.senderId === form.receiverId}>
              {busy ? "Envoi…" : "Envoyer la transaction"}
            </button>
          </form>

          <div className="scenarios">
            <div className="label">Scénarios rapides</div>
            <div className="chips">
              {scenarios.map((s) => (
                <button key={s.label} type="button" className="chip" onClick={() => void s.run()} disabled={list.length < 2}>
                  {s.label}
                </button>
              ))}
            </div>
          </div>

          <label className="toggle">
            <span>Trafic automatique · 1 transaction / 3 s</span>
            <input type="checkbox" role="switch" checked={auto} onChange={(e) => setAuto(e.target.checked)} />
          </label>
        </Card>

        <Card title="Flux en direct · table transactions" aside={`${feed.data?.length ?? 0} dernières`} className="sim__feed">
          {feed.error ? (
            <ErrorBox message={feed.error} onRetry={feed.reload} />
          ) : (
            <div className="tablewrap">
              <table className="table table--compact">
                <thead>
                  <tr>
                    <th scope="col">Heure</th>
                    <th scope="col">ID</th>
                    <th scope="col">De → À</th>
                    <th scope="col" className="num">Montant</th>
                    <th scope="col">Statut</th>
                  </tr>
                </thead>
                <tbody>
                  {(feed.data ?? []).map((t: Transaction) => (
                    <tr key={t.id}>
                      <td>{time(t.createdAt)}</td>
                      <th scope="row">{t.id}</th>
                      <td>
                        {t.senderName} → {t.receiverName}
                      </td>
                      <td className="num">{t.amount.toLocaleString("fr-FR")}</td>
                      <td>
                        <StatusBadge status={t.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="code">INSERT INTO transactions (…) VALUES (…) → NOTIFY new_transaction</div>
        </Card>
      </div>
    </>
  );
}
