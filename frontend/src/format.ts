import type { Decision, TransactionStatus } from "./api/types";

export const mad = (n: number) =>
  `${n.toLocaleString("fr-FR", { minimumFractionDigits: 0, maximumFractionDigits: 2 })} MAD`;

export const score = (n: number | null) => (n === null ? "—" : n.toFixed(2).replace(".", ","));

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

export const shortTime = (iso: string) =>
  new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });

export const dateTime = (iso: string) =>
  new Date(iso).toLocaleString("fr-FR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });

export const statusLabel: Record<TransactionStatus, string> = {
  received: "Reçue",
  approved: "Validée",
  pending_review: "En attente",
  blocked: "Bloquée",
};

export const decisionLabel: Record<Decision, string> = {
  approve: "Validée",
  block: "Bloquée",
  request_verification: "Vérification demandée",
};

export const riskLevel = (s: number) => (s >= 0.8 ? "high" : s >= 0.5 ? "medium" : "low");

export const actionLabel: Record<Decision, string> = {
  approve: "Valider",
  block: "Bloquer",
  request_verification: "Demander une vérification",
};
