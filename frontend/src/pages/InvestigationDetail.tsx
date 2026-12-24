import { Link, useParams } from "react-router-dom";
import { investigationsApi } from "../api/investigations";
import DetectionPanel from "../components/DetectionPanel";
import InvestigationPanel from "../components/InvestigationPanel";
import { ErrorBox, Loading, PageHead } from "../components/ui";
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
      <PageHead
        back={
          <>
            <Link to="/transactions">Transactions</Link> / <Link to={`/transactions/${tx.txId}`}>{tx.txId}</Link> / Enquête
          </>
        }
        title={`${formatAmount(tx.amount)} · ${tx.sourceId} → ${tx.targetId}`}
        text={
          <>
            Lieu {tx.location} · Type {tx.txType} · Enquête du {dateTime(investigation.data.createdAt)}
          </>
        }
      />
      <InvestigationPanel id={id} />
      <DetectionPanel txId={tx.txId} />
    </>
  );
}
