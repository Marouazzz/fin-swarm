-- FinSwarm — schéma PostgreSQL (proposition de départ, à adapter par l'équipe backend)
-- Chargé automatiquement par docker-compose au premier démarrage de la base.

CREATE TABLE IF NOT EXISTS clients (
    id              TEXT PRIMARY KEY,                 -- ex. 'C001'
    name            TEXT NOT NULL,
    account_number  TEXT NOT NULL UNIQUE,
    balance         NUMERIC(14, 2) NOT NULL DEFAULT 0,
    phone_masked    TEXT NOT NULL,                    -- jamais le numéro complet
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ne stocker que les 4 derniers chiffres : aucune donnée de carte complète, même fictive.
CREATE TABLE IF NOT EXISTS cards (
    id          SERIAL PRIMARY KEY,
    client_id   TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    last4       CHAR(4) NOT NULL,
    expiry      CHAR(5) NOT NULL,                     -- 'MM/AA'
    holder_name TEXT NOT NULL,
    UNIQUE (client_id, last4)
);

-- Événements de sécurité du compte (téléphone, appareil, mot de passe…)
CREATE TABLE IF NOT EXISTS security_events (
    id          SERIAL PRIMARY KEY,
    client_id   TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL CHECK (kind IN ('phone_changed', 'new_device', 'password_changed')),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bénéficiaires déjà utilisés par un client (le "répertoire")
CREATE TABLE IF NOT EXISTS beneficiaries (
    client_id       TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    beneficiary_id  TEXT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    added_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (client_id, beneficiary_id)
);

CREATE TABLE IF NOT EXISTS transactions (
    id              TEXT PRIMARY KEY,                 -- ex. 'TX-20931'
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    sender_id       TEXT NOT NULL REFERENCES clients(id),
    receiver_id     TEXT NOT NULL REFERENCES clients(id),
    amount          NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    type            TEXT NOT NULL,
    location        TEXT NOT NULL,
    card_last4      CHAR(4) NOT NULL,
    status          TEXT NOT NULL DEFAULT 'received'
                    CHECK (status IN ('received', 'approved', 'pending_review', 'blocked')),
    fraud_score     NUMERIC(4, 3),
    phone_changed   BOOLEAN NOT NULL DEFAULT false,   -- signaux au moment de la transaction
    new_device      BOOLEAN NOT NULL DEFAULT false,
    password_changed BOOLEAN NOT NULL DEFAULT false,
    is_fraud        BOOLEAN,                          -- label connu (données d'entraînement / historique)
    CHECK (sender_id <> receiver_id)
);
CREATE INDEX IF NOT EXISTS idx_tx_sender_time ON transactions (sender_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tx_receiver ON transactions (receiver_id);
CREATE SEQUENCE IF NOT EXISTS transaction_number START 20900;

CREATE TABLE IF NOT EXISTS alerts (
    id              TEXT PRIMARY KEY,                 -- ex. 'AL-0001'
    transaction_id  TEXT NOT NULL UNIQUE REFERENCES transactions(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    fraud_score     NUMERIC(4, 3) NOT NULL,
    main_reason     TEXT NOT NULL
);
CREATE SEQUENCE IF NOT EXISTS alert_number START 1;

-- Un résultat par agent et par alerte
CREATE TABLE IF NOT EXISTS agent_results (
    id          SERIAL PRIMARY KEY,
    alert_id    TEXT NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    agent       TEXT NOT NULL CHECK (agent IN ('fraud_detection', 'behavioral', 'reporter')),
    status      TEXT NOT NULL CHECK (status IN ('running', 'done', 'failed')),
    started_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    score       NUMERIC(4, 3),
    summary     TEXT NOT NULL DEFAULT '',
    findings    JSONB NOT NULL DEFAULT '[]'::jsonb,   -- [{label, value, severity}]
    UNIQUE (alert_id, agent)
);

CREATE TABLE IF NOT EXISTS reports (
    alert_id            TEXT PRIMARY KEY REFERENCES alerts(id) ON DELETE CASCADE,
    facts               JSONB NOT NULL DEFAULT '[]'::jsonb,
    hypotheses          JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommendation      TEXT NOT NULL,
    recommended_action  TEXT NOT NULL CHECK (recommended_action IN ('approve', 'block', 'request_verification')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS decisions (
    alert_id    TEXT PRIMARY KEY REFERENCES alerts(id) ON DELETE CASCADE,
    decision    TEXT NOT NULL CHECK (decision IN ('approve', 'block', 'request_verification')),
    comment     TEXT,
    decided_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Journal chronologique (alimente le "Déroulé" de chaque alerte)
CREATE TABLE IF NOT EXISTS audit_events (
    id          SERIAL PRIMARY KEY,
    alert_id    TEXT REFERENCES alerts(id) ON DELETE CASCADE,
    transaction_id TEXT REFERENCES transactions(id) ON DELETE CASCADE,
    at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    label       TEXT NOT NULL
);

-- Prévient le backend à chaque nouvelle transaction (LISTEN new_transaction côté Python).
CREATE OR REPLACE FUNCTION notify_new_transaction() RETURNS trigger AS $$
BEGIN
    PERFORM pg_notify('new_transaction', NEW.id);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_new_transaction ON transactions;
CREATE TRIGGER trg_new_transaction
    AFTER INSERT ON transactions
    FOR EACH ROW EXECUTE FUNCTION notify_new_transaction();
