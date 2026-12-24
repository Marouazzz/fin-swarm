import type {
  Alert,
  AlertDetail,
  AlertStatus,
  Client,
  Decision,
  Health,
  LiveEvent,
  Stats,
  Transaction,
  TransactionCreate,
} from "./types";

/** Tout ce dont l'interface a besoin. Deux implémentations : HTTP (vrai backend) et mock (démo). */
export interface ApiClient {
  health(): Promise<Health>;
  listClients(): Promise<Client[]>;
  listTransactions(limit?: number): Promise<Transaction[]>;
  createTransaction(input: TransactionCreate): Promise<Transaction>;
  listAlerts(status?: AlertStatus | "all"): Promise<Alert[]>;
  getAlert(id: string): Promise<AlertDetail>;
  decide(id: string, decision: Decision, comment?: string): Promise<AlertDetail>;
  stats(): Promise<Stats>;
  /** S'abonne aux événements temps réel. Renvoie la fonction de désabonnement. */
  subscribe(listener: (event: LiveEvent) => void): () => void;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      /* corps vide */
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return (await res.json()) as T;
}

export function createHttpClient(): ApiClient {
  return {
    health: () => request<Health>("/api/health"),
    listClients: () => request<Client[]>("/api/clients"),
    listTransactions: (limit = 50) => request<Transaction[]>(`/api/transactions?limit=${limit}`),
    createTransaction: (input) =>
      request<Transaction>("/api/transactions", { method: "POST", body: JSON.stringify(input) }),
    listAlerts: (status = "open") => request<Alert[]>(`/api/alerts?status=${status}`),
    getAlert: (id) => request<AlertDetail>(`/api/alerts/${encodeURIComponent(id)}`),
    decide: (id, decision, comment) =>
      request<AlertDetail>(`/api/alerts/${encodeURIComponent(id)}/decision`, {
        method: "POST",
        body: JSON.stringify({ decision, comment: comment ?? null }),
      }),
    stats: () => request<Stats>("/api/stats"),
    subscribe(listener) {
      let ws: WebSocket | null = null;
      let closed = false;
      let retry: number | undefined;
      const connect = () => {
        const proto = window.location.protocol === "https:" ? "wss" : "ws";
        ws = new WebSocket(`${proto}://${window.location.host}/ws/events`);
        ws.onmessage = (msg) => {
          try {
            listener(JSON.parse(msg.data) as LiveEvent);
          } catch {
            /* message invalide ignoré */
          }
        };
        ws.onclose = () => {
          if (!closed) retry = window.setTimeout(connect, 3000); // reconnexion automatique
        };
      };
      connect();
      return () => {
        closed = true;
        window.clearTimeout(retry);
        ws?.close();
      };
    },
  };
}
