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
  /** Horloge du jeu de données, qui n'a pas de dates. */
  timeStep: number;
  /** null : ancienne transaction du jeu de données S-FFSD. */
  status: PaymentStatus | null;
  isAlert: boolean;
  score: number | null;
  reasons: string[];
  createdAt: string | null;
  decidedAt: string | null;
  investigationId: string | null;
  investigationStatus: InvestigationStatus | null;
  /** Après enquête, sinon après le contrôle automatique. null : jamais évalué. */
  riskLevel: RiskLevel | null;
  investigatedLevel: RiskLevel | null;
  /** Probabilité du GNN pendant l'enquête. */
  fraudProbability: number | null;
}

export interface AlertDetail extends Payment {
  history: Array<{ at: string; decision: Decision; comment: string; analyst: string }>;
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

export interface RiskFactor {
  source: string;
  points: number;
  reason: string;
}

export interface Analysis {
  score: number;
  level: RiskLevel;
  factors: RiskFactor[];
  features: {
    currentAmount: number;
    averageAmount: number;
    stdAmount: number;
    historyTxCount: number;
    recentTxCount: number;
    isAmountSpike: boolean;
    isVelocityBurst: boolean;
    isNewTarget: boolean;
    isNewLocation: boolean;
    isNewType: boolean;
  };
  /** null : le GNN est éteint. */
  fraudProbability: number | null;
  hijackReason: string | null;
}

export interface Analytics {
  total: number;
  fraud: number;
  legitimate: number;
  unknown: number;
  highRiskOpen: number;
  heldAmount: number;
  periods: Array<{ start: number; end: number; fraud: number; legitimate: number }>;
  types: Array<{ txType: string; fraud: number; legitimate: number }>;
}

export interface Performance {
  state: "computing" | "ready" | "failed";
  tested: number;
  truePositive: number;
  falsePositive: number;
  falseNegative: number;
  trueNegative: number;
}

export interface SystemStatus {
  database: boolean;
  gnn: boolean;
  llmProvider: string;
  llmModel: string;
  /** null : service en ligne, non vérifié. */
  llm: boolean | null;
}

export type RiskFilter = "all" | "low" | "medium" | "high";

const post = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const api = {
  system: () => request<SystemStatus>("/api/system"),
  analytics: () => request<Analytics>("/api/analytics"),
  performance: () => request<Performance>("/api/performance"),
  stats: () => request<Stats>("/api/stats"),
  transactions: (params: { search?: string; status?: PaymentStatus | "all"; risk?: RiskFilter; before?: number; limit?: number }) => {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== "") query.set(key, String(value));
    return request<Payment[]>(`/api/transactions?${query}`);
  },
  transaction: (txId: string) => request<Payment>(`/api/transactions/${encodeURIComponent(txId)}`),
  analysis: (txId: number) => request<Analysis>(`/api/transactions/${txId}/analysis`),
  createPayment: (input: PaymentCreate) => request<Payment>("/api/payments", post(input)),
  alerts: (status: "open" | "closed") => request<Payment[]>(`/api/alerts?status=${status}`),
  alert: (txId: string) => request<AlertDetail>(`/api/alerts/${encodeURIComponent(txId)}`),
  decide: (txId: number, decision: Decision, comment: string, analyst: string) =>
    request<AlertDetail>(`/api/alerts/${txId}/decision`, post({ decision, comment, analyst })),
  investigateAgain: (txId: number) => request<AlertDetail>(`/api/alerts/${txId}/investigate`, { method: "POST" }),
  simulator: () => request<SimulatorOptions>("/api/simulator"),
  profile: (accountId: string) => request<SenderProfile>(`/api/accounts/${encodeURIComponent(accountId)}/profile`),
};
