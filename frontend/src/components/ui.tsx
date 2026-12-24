import type { ReactNode } from "react";
import type { RiskLevel } from "../api/investigations";
import type { PaymentStatus } from "../api/platform";
import { RISK_NAMES, STATUS_NAMES } from "../format";

export function StatusBadge({ status }: { status: PaymentStatus | null }) {
  if (status === null) return <span className="status muted">Ancienne donnée</span>;
  return <span className={`status status--${status}`}>● {STATUS_NAMES[status]}</span>;
}

export function RiskBadge({ level }: { level: RiskLevel | null }) {
  if (level === null) return <span className="muted">—</span>;
  return <b className={`risk--${level}`}>{RISK_NAMES[level]}</b>;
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
