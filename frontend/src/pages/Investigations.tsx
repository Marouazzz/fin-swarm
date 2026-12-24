import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { investigationsApi } from "../api/investigations";
import { Card, ErrorBox } from "../components/ui";

const EXAMPLES = [110, 4013, 2, 698];

/** Lance une enquête des agents sur une transaction, puis ouvre sa page. */
export default function Investigations() {
  const [txId, setTxId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { investigationId } = await investigationsApi.start(Number(txId));
      navigate(`/investigations/${investigationId}`);
    } catch (err) {
      // Backend éteint : le proxy de Vite répond 500 sans message.
      const down = err instanceof ApiError && err.status === 500;
      setError(down ? "Le backend ne répond pas. Vérifiez qu'il est démarré." : err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  };

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Enquêtes</h1>
          <p className="muted">Les agents analysent une transaction de la base et écrivent un rapport.</p>
        </div>
      </div>
      <Card title="Lancer une enquête">
        <form className="launch" onSubmit={submit}>
          <label>
            Numéro de la transaction
            <input type="number" min={1} step={1} required autoFocus value={txId} onChange={(e) => setTxId(e.target.value)} />
          </label>
          <button type="submit" className="btn btn--primary" disabled={busy}>
            {busy ? "Démarrage…" : "Lancer l'enquête"}
          </button>
          <div className="chips">
            {EXAMPLES.map((n) => (
              <button key={n} type="button" className="chip" disabled={busy} onClick={() => setTxId(String(n))}>
                {n}
              </button>
            ))}
          </div>
        </form>
        {error && (
          <div style={{ marginTop: 14 }}>
            <ErrorBox message={error} />
          </div>
        )}
        <p className="small muted" style={{ marginTop: 14 }}>
          Cette page utilise toujours les vrais agents et la vraie base, même en mode démo.
        </p>
      </Card>
    </>
  );
}
