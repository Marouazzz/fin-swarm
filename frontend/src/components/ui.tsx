import { useEffect, useRef, useState, type ReactNode } from "react";
import type { RiskLevel } from "../api/investigations";
import type { PaymentStatus } from "../api/platform";
import { RISK_NAMES, STATUS_NAMES } from "../format";

export function StatusBadge({ status }: { status: PaymentStatus | null }) {
  if (status === null) return <span className="muted">Ancienne donnée</span>;
  return <span className={`tag tag--${status}`}>{STATUS_NAMES[status]}</span>;
}

export function RiskBadge({ level }: { level: RiskLevel | null }) {
  if (level === null) return <span className="muted">Non évalué</span>;
  return <span className={`tag tag--${level}`}>{RISK_NAMES[level]}</span>;
}

export function PageHead({ title, text, back, children }: { title: ReactNode; text?: ReactNode; back?: ReactNode; children?: ReactNode }) {
  return (
    <div className="pagehead">
      <div>
        {back && <div className="small muted">{back}</div>}
        <h1 className={back ? "h1--big" : ""}>{title}</h1>
        {text && <div className="muted">{text}</div>}
      </div>
      {children}
    </div>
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
        <button type="button" className="btn" onClick={onRetry}>
          Réessayer
        </button>
      )}
    </div>
  );
}

export function Loading() {
  return (
    <div className="loading" role="status">
      <span className="sr-only">Chargement…</span>
    </div>
  );
}

/** Nombre qui monte jusqu'à sa valeur. */
export function Counter({ value, format }: { value: number; format: (n: number) => string }) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    const start = from.current;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let begin = 0;
    const step = (now: number) => {
      begin ||= now;
      const t = still ? 1 : Math.min((now - begin) / 900, 1);
      from.current = t === 1 ? value : start + (value - start) * (1 - (1 - t) ** 3);
      setShown(from.current);
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return <>{format(shown)}</>;
}

/** Fenêtre de confirmation. Échap ou « Annuler » la ferme sans rien faire. */
export function Confirm({ title, text, action, danger, onConfirm, onClose }: {
  title: string;
  text: ReactNode;
  action: string;
  danger?: boolean;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog?.open) dialog?.showModal();
  }, []);
  return (
    <dialog ref={ref} className="dialog" onClose={onClose} aria-labelledby="confirm-title">
      <h2 id="confirm-title">{title}</h2>
      <p>{text}</p>
      <div className="dialog__buttons">
        <button type="button" className="btn" onClick={onClose}>
          Annuler
        </button>
        <button type="button" className={`btn ${danger ? "btn--danger" : "btn--primary"}`} onClick={onConfirm}>
          {action}
        </button>
      </div>
    </dialog>
  );
}
