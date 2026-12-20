// Contrat de données entre le frontend et le backend.
// Le backend (backend/app/schemas.py) renvoie exactement ces formes, en camelCase.

export type TransactionStatus = "received" | "approved" | "pending_review" | "blocked";
export type AlertStatus = "open" | "closed";
export type Decision = "approve" | "block" | "request_verification";
export type AgentName = "fraud_detection" | "behavioral" | "reporter";
export type Severity = "info" | "warning" | "critical";

export interface Client {
  id: string;
  name: string;
  accountNumber: string;
  balance: number;
  cardLast4: string;
  cardExpiry: string; // "MM/AA"
  phone: string; // masqué, ex. "+212 6•• •• 47 12"
}

export interface SecuritySignals {
  phoneChanged: boolean;
  newDevice: boolean;
  passwordChanged: boolean;
}

export interface TransactionCreate {
  senderId: string;
  receiverId: string;
  amount: number;
  type: string;
  location: string;
  signals: SecuritySignals;
}

export interface Transaction {
  id: string;
  createdAt: string; // ISO 8601
  senderId: string;
  senderName: string;
  receiverId: string;
  receiverName: string;
  amount: number;
  type: string;
  location: string;
  cardLast4: string;
  status: TransactionStatus;
  fraudScore: number | null;
  signals: SecuritySignals;
}

export interface Finding {
  label: string;
  value: string;
  severity: Severity;
}

export interface AgentResult {
  agent: AgentName;
  status: "running" | "done" | "failed";
  startedAt: string;
  finishedAt: string | null;
  score: number | null; // utilisé par l'agent de détection
  summary: string;
  findings: Finding[];
}

export interface Report {
  facts: string[];
  hypotheses: string[];
  recommendation: string;
  recommendedAction: Decision;
}

export interface TimelineEvent {
  at: string;
  label: string;
}

export interface Alert {
  id: string;
  transactionId: string;
  createdAt: string;
  status: AlertStatus;
  decision: Decision | null;
  decidedAt: string | null;
  fraudScore: number;
  mainReason: string;
  senderName: string;
  receiverName: string;
  amount: number;
}

export interface AlertDetail extends Alert {
  transaction: Transaction;
  agentResults: AgentResult[];
  report: Report | null;
  timeline: TimelineEvent[];
}

export interface Stats {
  transactionsToday: number;
  openAlerts: number;
  blocked: number;
  avgDecisionMinutes: number | null;
}

export interface Health {
  database: "connected" | "disconnected";
  mode: "mock" | "api";
}

// Événements temps réel envoyés sur le WebSocket /ws/events
export type LiveEvent =
  | { type: "transaction.created"; payload: Transaction }
  | { type: "transaction.updated"; payload: Transaction }
  | { type: "alert.created"; payload: Alert }
  | { type: "alert.updated"; payload: Alert };
