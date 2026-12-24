import type { Decision, PaymentStatus } from "./api/platform";
import type { InvestigationStatus, RiskLevel } from "./api/investigations";

/** Les données S-FFSD ne précisent aucune devise : on affiche seulement le nombre. */
export const formatAmount = (n: number) => n.toLocaleString("fr-FR", { maximumFractionDigits: 2 });

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export const STATUS_NAMES: Record<PaymentStatus, string> = {
  approved: "Validé",
  to_review: "À traiter",
  waiting_client: "Attente client",
  blocked: "Bloqué",
};

export const DECISION_NAMES: Record<Decision, string> = {
  approve: "Paiement validé",
  block: "Paiement bloqué",
  request_verification: "Vérification demandée au client",
};

export const RISK_NAMES: Record<RiskLevel, string> = { low: "Faible", medium: "Moyen", high: "Élevé", critical: "Critique" };

export const INVESTIGATION_NAMES: Record<InvestigationStatus, string> = {
  running: "En cours",
  completed: "Terminée",
  pending: "Terminée, preuves à vérifier",
  failed: "Échec",
};

export const formatPercent = (n: number) => n.toLocaleString("fr-FR", { style: "percent", maximumFractionDigits: 1 });

export const RISK_COLORS: Record<RiskLevel, string> = {
  low: "var(--ok)",
  medium: "var(--medium)",
  high: "var(--high)",
  critical: "var(--high)",
};
