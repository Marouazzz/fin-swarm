import type { ReactNode } from "react";
import type { TransactionStatus } from "../api/types";
import { riskLevel, score as fmtScore, statusLabel } from "../format";

export function StatusBadge({ status }: { status: TransactionStatus }) {
  return <span className={`status status--${status}`}>● {statusLabel[status]}</span>;
}

export function ScoreBar({ value }: { value: number | null }) {
  if (value === null) return <span className="muted">—</span>;
  const level = riskLevel(value);
  return (
    <span className="scorebar">
      <span className="scorebar__track" aria-hidden="true">
        <span className={`scorebar__fill scorebar__fill--${level}`} style={{ width: `${Math.round(value * 100)}%` }} />
      </span>
      <b className={`risk--${level}`}>{fmtScore(value)}</b>
    </span>
  );
}

export function Card({ title, aside, children, className = "" }: { title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || aside) && (
        <div className="card__head">
          {title && <h2>{title}</h2>}
          {aside && <span className="muted small">{aside}</span>}
        </div>
      )}
      {children}
    </section>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="error" role="alert">
      <span>{message}</span>
      {onRetry && (
        <button type="button" className="btn btn--ghost" onClick={onRetry}>
          Réessayer
        </button>
      )}
    </div>
  );
}

export function Loading() {
  return <p className="muted">Chargement…</p>;
}
