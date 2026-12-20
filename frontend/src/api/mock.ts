/**
 * MODE DÉMO — fausse API qui tourne dans le navigateur.
 *
 * Elle imite le futur backend pour que l'interface soit utilisable dès maintenant :
 * - une petite "base" en mémoire (sauvegardée dans le localStorage) ;
 * - les 3 agents simulés par des règles simples (PAS les vrais modèles) ;
 * - des événements temps réel, comme le futur WebSocket.
 *
 * Quand le backend est prêt : VITE_USE_MOCK=false dans frontend/.env, ce fichier n'est plus utilisé.
 */
import type { ApiClient } from "./client";
import type {
  AgentResult,
  Alert,
  AlertDetail,
  Client,
  Decision,
  Finding,
  LiveEvent,
  Report,
  Transaction,
  TransactionCreate,
} from "./types";

const STORAGE_KEY = "finswarm-demo-v1";
const ALERT_THRESHOLD = 0.5;

interface Profile {
  avgAmount: number;
  knownBeneficiaries: string[];
}

interface DemoDb {
  clients: Client[];
  profiles: Record<string, Profile>;
  /** Comptes reliés à des fraudes confirmées (ce que le GNN verrait dans le graphe). */
  fraudLinks: Record<string, number>;
  transactions: Transaction[];
  alerts: AlertDetail[];
  nextTx: number;
  nextAlert: number;
}

// ---------------------------------------------------------------- données initiales

function seed(): DemoDb {
  const clients: Client[] = [
    { id: "C001", name: "Salma A.", accountNumber: "0071 2234 5590", balance: 19240, cardLast4: "4821", cardExpiry: "09/28", phone: "+212 6•• •• 47 12" },
    { id: "C002", name: "Karim B.", accountNumber: "0071 8812 0043", balance: 2110, cardLast4: "7710", cardExpiry: "03/27", phone: "+212 6•• •• 90 05" },
    { id: "C003", name: "Youssef E.", accountNumber: "0071 5521 7781", balance: 8730, cardLast4: "1934", cardExpiry: "11/29", phone: "+212 6•• •• 12 64" },
    { id: "C004", name: "Nadia I.", accountNumber: "0071 3390 1128", balance: 12400, cardLast4: "6652", cardExpiry: "05/28", phone: "+212 6•• •• 33 81" },
    { id: "C005", name: "Omar T.", accountNumber: "0071 7745 2201", balance: 5960, cardLast4: "3307", cardExpiry: "08/27", phone: "+212 6•• •• 58 20" },
    { id: "C006", name: "Leila M.", accountNumber: "0071 1102 6634", balance: 3380, cardLast4: "9045", cardExpiry: "01/29", phone: "+212 6•• •• 71 49" },
    { id: "C007", name: "Rania K.", accountNumber: "0071 6618 9902", balance: 4520, cardLast4: "2286", cardExpiry: "07/28", phone: "+212 6•• •• 04 37" },
    { id: "C008", name: "Hamza D.", accountNumber: "0071 2207 4415", balance: 6890, cardLast4: "5573", cardExpiry: "12/27", phone: "+212 6•• •• 26 93" },
  ];
  const profiles: Record<string, Profile> = {
    C001: { avgAmount: 1320, knownBeneficiaries: ["C003", "C004"] },
    C002: { avgAmount: 400, knownBeneficiaries: ["C001"] },
    C003: { avgAmount: 900, knownBeneficiaries: ["C006", "C004"] },
    C004: { avgAmount: 650, knownBeneficiaries: ["C005", "C001"] },
    C005: { avgAmount: 460, knownBeneficiaries: ["C004"] },
    C006: { avgAmount: 520, knownBeneficiaries: ["C003"] },
    C007: { avgAmount: 300, knownBeneficiaries: ["C008"] },
    C008: { avgAmount: 1100, knownBeneficiaries: ["C007", "C003"] },
  };
  const db: DemoDb = {
    clients,
    profiles,
    fraudLinks: { C002: 3 },
    transactions: [],
    alerts: [],
    nextTx: 20900,
    nextAlert: 1,
  };

  // Un peu d'historique pour que les écrans ne soient pas vides au premier lancement.
  const now = Date.now();
  const history: Array<[string, string, number, number, Partial<TransactionCreate["signals"]>?]> = [
    ["C004", "C005", 320, 52],
    ["C003", "C006", 1150, 49],
    ["C005", "C004", 75, 44],
    ["C006", "C003", 600, 38],
    ["C002", "C001", 90, 31],
    ["C007", "C002", 1500, 26, { phoneChanged: true }],
    ["C008", "C003", 2700, 20],
    ["C005", "C006", 4200, 14, { newDevice: true }],
    ["C007", "C008", 280, 6],
  ];
  for (const [from, to, amount, minutesAgo, signals] of history) {
    const tx = buildTransaction(db, {
      senderId: from,
      receiverId: to,
      amount,
      type: "Virement",
      location: "Casablanca",
      signals: { phoneChanged: false, newDevice: false, passwordChanged: false, ...signals },
    }, new Date(now - minutesAgo * 60_000));
    db.transactions.unshift(tx);
    const analysis = analyze(db, tx);
    tx.fraudScore = analysis.score;
    if (analysis.score >= ALERT_THRESHOLD) {
      tx.status = "pending_review";
      db.alerts.unshift(buildAlert(db, tx, analysis, new Date(tx.createdAt)));
    } else {
      tx.status = "approved";
    }
  }
  return db;
}

// ---------------------------------------------------------------- persistance

function load(): DemoDb {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw) as DemoDb;
  } catch {
    /* localStorage indisponible : on repart des données initiales */
  }
  return seed();
}

function save(db: DemoDb) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(db));
  } catch {
    /* sans importance en démo */
  }
}

// ---------------------------------------------------------------- "agents" simulés

interface Analysis {
  score: number;
  mainReason: string;
  agentResults: AgentResult[];
  report: Report;
}

const fmtMad = (n: number) => `${Math.round(n).toLocaleString("fr-FR")} MAD`;

function buildTransaction(db: DemoDb, input: TransactionCreate, at = new Date()): Transaction {
  const sender = db.clients.find((c) => c.id === input.senderId);
  const receiver = db.clients.find((c) => c.id === input.receiverId);
  if (!sender || !receiver) throw new Error("Client inconnu");
  return {
    id: `TX-${db.nextTx++}`,
    createdAt: at.toISOString(),
    senderId: sender.id,
    senderName: sender.name,
    receiverId: receiver.id,
    receiverName: receiver.name,
    amount: input.amount,
    type: input.type,
    location: input.location,
    cardLast4: sender.cardLast4,
    status: "received",
    fraudScore: null,
    signals: input.signals,
  };
}

/** Remplace les 3 agents du backend par des règles lisibles. */
function analyze(db: DemoDb, tx: Transaction): Analysis {
  const profile = db.profiles[tx.senderId] ?? { avgAmount: 500, knownBeneficiaries: [] };
  const sender = db.clients.find((c) => c.id === tx.senderId);
  const ratio = tx.amount / Math.max(profile.avgAmount, 1);
  const hour = new Date(tx.createdAt).getHours();
  const night = hour < 6;
  const newBeneficiary = !profile.knownBeneficiaries.includes(tx.receiverId);
  const fraudLinks = db.fraudLinks[tx.receiverId] ?? 0;
  const since = new Date(tx.createdAt).getTime() - 10 * 60_000;
  // Transactions du même émetteur dans les 10 minutes précédentes.
  const burst = db.transactions.filter(
    (t) =>
      t.senderId === tx.senderId &&
      t.id !== tx.id &&
      new Date(t.createdAt).getTime() >= since &&
      t.createdAt <= tx.createdAt,
  ).length;
  const shareOfBalance = sender ? tx.amount / Math.max(sender.balance, 1) : 0;

  // --- Agent de détection (score)
  let score = 0.05;
  if (ratio > 10) score += 0.35;
  else if (ratio > 5) score += 0.3;
  else if (ratio > 3) score += 0.12;
  if (tx.signals.phoneChanged) score += 0.2;
  if (tx.signals.newDevice) score += 0.15;
  if (tx.signals.passwordChanged) score += 0.08;
  if (fraudLinks > 0) score += 0.25;
  if (newBeneficiary) score += 0.06;
  if (night) score += 0.07;
  if (burst >= 4) score += 0.4;
  if (shareOfBalance >= 0.9) score += 0.1;
  score = Math.round(Math.min(score, 0.99) * 100) / 100;

  const detectionFindings: Finding[] = [];
  if (fraudLinks > 0)
    detectionFindings.push({ label: "Graphe", value: `${tx.receiverName} est relié à ${fraudLinks} transactions frauduleuses`, severity: "critical" });
  if (ratio > 5)
    detectionFindings.push({ label: "Anomalie", value: "Transaction atypique (outlier)", severity: "warning" });
  if (burst >= 4)
    detectionFindings.push({ label: "Rafale", value: `${burst + 1} transactions en 10 min`, severity: "critical" });
  if (detectionFindings.length === 0)
    detectionFindings.push({ label: "Graphe", value: "Aucun lien suspect détecté", severity: "info" });

  // --- Agent comportemental
  const behavioralFindings: Finding[] = [
    { label: "Montant habituel", value: fmtMad(profile.avgAmount), severity: "info" },
    {
      label: "Écart",
      value: ratio >= 1.5 ? `${ratio.toFixed(ratio >= 10 ? 0 : 1).replace(".", ",")}× la moyenne` : "dans la norme",
      severity: ratio > 5 ? "critical" : ratio > 3 ? "warning" : "info",
    },
    { label: "Heure", value: night ? "opération de nuit" : "horaire habituel", severity: night ? "warning" : "info" },
    { label: "Bénéficiaire", value: newBeneficiary ? "nouveau" : "déjà connu", severity: newBeneficiary ? "warning" : "info" },
    { label: "Téléphone", value: tx.signals.phoneChanged ? "modifié récemment" : "inchangé", severity: tx.signals.phoneChanged ? "critical" : "info" },
    { label: "Appareil", value: tx.signals.newDevice ? "nouvel appareil" : "habituel", severity: tx.signals.newDevice ? "warning" : "info" },
    { label: "Mot de passe", value: tx.signals.passwordChanged ? "modifié récemment" : "inchangé", severity: tx.signals.passwordChanged ? "warning" : "info" },
  ];
  if (shareOfBalance >= 0.9)
    behavioralFindings.push({ label: "Solde", value: `${Math.round(shareOfBalance * 100)} % du solde`, severity: "critical" });

  // --- Agent rapporteur
  const facts = [...detectionFindings, ...behavioralFindings]
    .filter((f) => f.severity !== "info")
    .map((f) => `${f.label} : ${f.value}`);
  const hypotheses: string[] = [];
  if (tx.signals.phoneChanged) hypotheses.push("Prise de contrôle du compte (SIM swap)");
  if (fraudLinks > 0) hypotheses.push(`${tx.receiverName} : compte de mule probable`);
  if (burst >= 4) hypotheses.push("Test de carte ou vidage du compte en rafale");
  if (hypotheses.length === 0 && score >= ALERT_THRESHOLD) hypotheses.push("Comportement inhabituel à confirmer avec le client");
  const recommendedAction: Decision = score >= 0.8 ? "block" : "request_verification";
  const recommendation =
    recommendedAction === "block"
      ? "Bloquer la transaction et contacter le client par un canal vérifié."
      : "Demander une vérification au client avant de valider.";

  const reasons = [
    tx.signals.phoneChanged && "Téléphone modifié",
    ratio > 3 && `montant ${Math.round(ratio)}× la moyenne`,
    fraudLinks > 0 && "bénéficiaire lié à des fraudes",
    burst >= 4 && `${burst + 1} virements en 10 min`,
    tx.signals.newDevice && "nouvel appareil",
  ].filter(Boolean) as string[];
  const mainReason = reasons.slice(0, 2).join(" + ") || "Score au-dessus du seuil";

  const t0 = new Date(tx.createdAt).getTime();
  const iso = (ms: number) => new Date(t0 + ms).toISOString();
  return {
    score,
    mainReason: mainReason.charAt(0).toUpperCase() + mainReason.slice(1),
    report: { facts, hypotheses, recommendation, recommendedAction },
    agentResults: [
      { agent: "fraud_detection", status: "done", startedAt: iso(300), finishedAt: iso(900), score, summary: score >= 0.8 ? "Risque élevé" : score >= ALERT_THRESHOLD ? "Risque moyen" : "Risque faible", findings: detectionFindings },
      { agent: "behavioral", status: "done", startedAt: iso(900), finishedAt: iso(1600), score: null, summary: `Comparé à l'historique de ${tx.senderName}`, findings: behavioralFindings },
      { agent: "reporter", status: "done", startedAt: iso(1600), finishedAt: iso(2300), score: null, summary: recommendation, findings: [] },
    ],
  };
}

function buildAlert(db: DemoDb, tx: Transaction, a: Analysis, at: Date): AlertDetail {
  return {
    id: `AL-${String(db.nextAlert++).padStart(4, "0")}`,
    transactionId: tx.id,
    createdAt: at.toISOString(),
    status: "open",
    decision: null,
    decidedAt: null,
    fraudScore: a.score,
    mainReason: a.mainReason,
    senderName: tx.senderName,
    receiverName: tx.receiverName,
    amount: tx.amount,
    transaction: tx,
    agentResults: a.agentResults,
    report: a.report,
    timeline: [
      { at: tx.createdAt, label: "Transaction reçue" },
      { at: a.agentResults[0].finishedAt!, label: `Détection · score ${a.score.toFixed(2).replace(".", ",")}` },
      { at: a.agentResults[1].finishedAt!, label: "Analyse comportementale" },
      { at: a.agentResults[2].finishedAt!, label: "Rapport généré" },
    ],
  };
}

const toSummary = (d: AlertDetail): Alert => {
  const { transaction: _t, agentResults: _a, report: _r, timeline: _tl, ...summary } = d;
  return summary;
};

// ---------------------------------------------------------------- client mock

export function createMockClient(): ApiClient & { resetDemo(): Promise<void> } {
  let db = load();
  const listeners = new Set<(e: LiveEvent) => void>();
  const emit = (e: LiveEvent) => listeners.forEach((l) => l(e));
  const delay = (ms: number) => new Promise((r) => setTimeout(r, ms));
  const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x)) as T;

  const applyBalance = (tx: Transaction) => {
    const s = db.clients.find((c) => c.id === tx.senderId);
    const r = db.clients.find((c) => c.id === tx.receiverId);
    if (s && r) {
      s.balance = Math.round((s.balance - tx.amount) * 100) / 100;
      r.balance = Math.round((r.balance + tx.amount) * 100) / 100;
    }
  };

  const findAlert = (id: string) => {
    const a = db.alerts.find((x) => x.id === id);
    if (!a) throw new Error(`Alerte ${id} introuvable`);
    return a;
  };

  return {
    async health() {
      return { database: "connected", mode: "mock" };
    },
    async listClients() {
      return clone(db.clients);
    },
    async listTransactions(limit = 50) {
      return clone(db.transactions.slice(0, limit));
    },
    async createTransaction(input) {
      if (input.senderId === input.receiverId) throw new Error("L'émetteur et le bénéficiaire doivent être différents.");
      if (!(input.amount > 0)) throw new Error("Le montant doit être positif.");
      const tx = buildTransaction(db, input);
      db.transactions.unshift(tx);
      save(db);
      emit({ type: "transaction.created", payload: clone(tx) });

      // Traitement asynchrone, comme le ferait le backend après NOTIFY.
      void (async () => {
        await delay(700);
        const a = analyze(db, tx);
        tx.fraudScore = a.score;
        if (a.score >= ALERT_THRESHOLD) {
          tx.status = "pending_review";
          const alert = buildAlert(db, tx, a, new Date());
          db.alerts.unshift(alert);
          save(db);
          emit({ type: "transaction.updated", payload: clone(tx) });
          emit({ type: "alert.created", payload: toSummary(alert) });
        } else {
          tx.status = "approved";
          applyBalance(tx);
          save(db);
          emit({ type: "transaction.updated", payload: clone(tx) });
        }
      })();
      return clone(tx);
    },
    async listAlerts(status = "open") {
      const list = status === "all" ? db.alerts : db.alerts.filter((a) => a.status === status);
      return list.map(toSummary);
    },
    async getAlert(id) {
      return clone(findAlert(id));
    },
    async decide(id, decision: Decision, comment) {
      const alert = findAlert(id);
      if (alert.status === "closed") throw new Error("Cette alerte est déjà traitée.");
      alert.status = "closed";
      alert.decision = decision;
      alert.decidedAt = new Date().toISOString();
      const labels: Record<Decision, string> = {
        approve: "Transaction validée par l'admin",
        block: "Transaction bloquée par l'admin",
        request_verification: "Vérification demandée au client",
      };
      alert.timeline.push({ at: alert.decidedAt, label: labels[decision] + (comment ? ` — ${comment}` : "") });
      const tx = db.transactions.find((t) => t.id === alert.transactionId);
      if (tx) {
        if (decision === "approve") {
          tx.status = "approved";
          applyBalance(tx);
        } else if (decision === "block") tx.status = "blocked";
        alert.transaction = tx;
        emit({ type: "transaction.updated", payload: clone(tx) });
      }
      save(db);
      emit({ type: "alert.updated", payload: toSummary(alert) });
      return clone(alert);
    },
    async stats() {
      const today = new Date().toDateString();
      const closed = db.alerts.filter((a) => a.decidedAt);
      const avg =
        closed.length === 0
          ? null
          : Math.round(
              closed.reduce((s, a) => s + (new Date(a.decidedAt!).getTime() - new Date(a.createdAt).getTime()), 0) /
                closed.length /
                60_000,
            );
      return {
        transactionsToday: db.transactions.filter((t) => new Date(t.createdAt).toDateString() === today).length,
        openAlerts: db.alerts.filter((a) => a.status === "open").length,
        blocked: db.transactions.filter((t) => t.status === "blocked").length,
        avgDecisionMinutes: avg,
      };
    },
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    async resetDemo() {
      db = seed();
      save(db);
    },
  };
}
