import { Link, useParams } from "react-router-dom";
import { investigationsApi } from "../api/investigations";
import InvestigationPanel from "../components/InvestigationPanel";
import { ErrorBox, Loading } from "../components/ui";
import { dateTime, formatAmount } from "../format";
import { useAsync } from "../hooks/useAsync";

/** Enquête lancée à la main sur une transaction, sans alerte. */
export default function InvestigationDetail() {
  const { id = "" } = useParams();
  const investigation = useAsync(() => investigationsApi.get(id), [id]);

  if (!investigation.data)
    return investigation.error ? <ErrorBox message={investigation.error} onRetry={investigation.reload} /> : <Loading />;

  const tx = investigation.data.transaction;
  return (
    <>
      <div className="pagehead">
        <div>
          <div className="small muted">
            <Link to="/transactions">Transactions</Link> / {tx.txId}
          </div>
          <h1 className="h1--big">
            {formatAmount(tx.amount)} · {tx.sourceId} → {tx.targetId}
          </h1>
          <div className="muted">
            Lieu {tx.location} · Type {tx.txType} · Enquête du {dateTime(investigation.data.createdAt)}
          </div>
        </div>
      </div>
      <InvestigationPanel id={id} />
    </>
  );
}
