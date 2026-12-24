// Paiements, alertes et simulateur. Les formes correspondent à backend/app/schemas.py.
import { request } from "./client";
import type { InvestigationStatus, RiskLevel } from "./investigations";

export type PaymentStatus = "approved" | "to_review" | "waiting_client" | "blocked";
export type Decision = "approve" | "block" | "request_verification";

export interface PaymentCreate {
  sourceId: string;
  targetId: string;
  amount: number;
  location: string;
  txType: string;
}

export interface Payment extends PaymentCreate {
  txId: number;
  /** null : ancienne transaction du jeu de données S-FFSD. */
  status: PaymentStatus | null;
  isAlert: boolean;
  score: number | null;
  reasons: string[];
  createdAt: string | null;
  decidedAt: string | null;
  investigationId: string | null;
  investigationStatus: InvestigationStatus | null;
  riskLevel: RiskLevel | null;
}

export interface AlertDetail extends Payment {
  history: Array<{ at: string; decision: Decision; comment: string }>;
  senderTxCount: number;
  senderAverageAmount: number | null;
}

export interface Stats {
  paymentsToday: number;
  autoApprovedToday: number;
  toReview: number;
  waitingClient: number;
  blockedAmount: number;
  falseAlerts: number;
  confirmedFrauds: number;
}

export interface SimulatorOptions {
  senders: string[];
  targets: string[];
  locations: string[];
  types: string[];
  restrictedTarget: string;
}

export interface SenderProfile {
  accountId: string;
  txCount: number;
  averageAmount: number;
  usualTarget: string;
  usualLocation: string;
  usualType: string;
  newTarget: string;
  newLocation: string;
  newType: string;
}

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  health: () => request<{ database: "connected" | "disconnected" }>("/api/health"),
  stats: () => request<Stats>("/api/stats"),
  transactions: (params: { search?: string; status?: PaymentStatus | "all"; before?: number; limit?: number }) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== "") query.set(key, String(value));
    return request<Payment[]>(`/api/transactions?${query}`);
  },
  createPayment: (input: PaymentCreate) => request<Payment>("/api/payments", post(input)),
  alerts: (status: "open" | "closed") => request<Payment[]>(`/api/alerts?status=${status}`),
  alert: (txId: string) => request<AlertDetail>(`/api/alerts/${encodeURIComponent(txId)}`),
  decide: (txId: number, decision: Decision, comment: string) =>
    request<AlertDetail>(`/api/alerts/${txId}/decision`, post({ decision, comment })),
  investigateAgain: (txId: number) => request<AlertDetail>(`/api/alerts/${txId}/investigate`, { method: "POST" }),
  simulator: () => request<SimulatorOptions>("/api/simulator"),
  profile: (accountId: string) => request<SenderProfile>(`/api/accounts/${encodeURIComponent(accountId)}/profile`),
};
