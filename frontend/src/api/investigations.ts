// Enquêtes menées par les agents LangGraph (dossier agents/).
// Ces appels vont toujours vers le vrai backend, même en mode démo (VITE_USE_MOCK=true).
// Les formes correspondent à backend/app/schemas.py.
import { request } from "./client";

export type RiskLevel = "low" | "medium" | "high" | "critical";
export type InvestigationStatus = "pending" | "running" | "completed" | "failed";

export interface Investigation {
  investigationId: string;
  status: InvestigationStatus;
  riskLevel: RiskLevel | null;
  gnnScore: number | null;
  cycleCount: number;
  createdAt: string;
  completedAt: string | null;
  transaction: {
    txId: number;
    sourceId: string;
    targetId: string;
    amount: number;
    location: string;
    txType: string;
  };
  selectedAgents: string[];
  finishedAgents: string[];
  error: string | null;
}

export interface InvestigationReport {
  investigationId: string;
  createdAt: string;
  riskLevel: RiskLevel;
  riskScore: number;
  riskFactors: Array<{ source: string; points: number; reason: string }>;
  summary: string;
  verified: boolean;
  findings: Array<{ agent: string; summary: string; confidence: number | null }>;
  financialImpact: {
    totalExposedAmount: number;
    breakdown: {
      targetTransaction: number;
      senderOtherTransactions: number;
      confirmedFraudToSameReceiver: number;
    };
    affectedAccountCount: number;
    affectedAccounts: Array<{
      accountId: string;
      role: string;
      amountSent: number;
      amountReceived: number;
      txCount: number;
    }>;
    relatedFlowCount: number;
  };
  nextSteps: string[];
  openQuestions: string[];
}

export interface AuditEvent {
  eventId: number;
  createdAt: string;
  actor: string;
  action: string;
  details: Record<string, unknown>;
}

const path = (id: string) => `/api/investigations/${encodeURIComponent(id)}`;

export const investigationsApi = {
  start: (txId: number) =>
    request<{ investigationId: string }>("/api/investigate", { method: "POST", body: JSON.stringify({ txId }) }),
  get: (id: string) => request<Investigation>(path(id)),
  report: (id: string) => request<InvestigationReport>(`${path(id)}/report`),
  audit: (id: string) => request<AuditEvent[]>(`${path(id)}/audit`),
};
