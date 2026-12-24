-- Suivi des nouveaux paiements. Exécuté à chaque démarrage du backend, sans effacer de données.
-- Les tables du projet (db/schema.sql) ne sont pas modifiées.
CREATE TABLE IF NOT EXISTS payment_reviews (
    tx_id             BIGINT PRIMARY KEY REFERENCES transactions(tx_id) ON DELETE CASCADE,
    status            VARCHAR(16) NOT NULL
                      CHECK (status IN ('approved', 'to_review', 'waiting_client', 'blocked')),
    is_alert          BOOLEAN NOT NULL,               -- false : accepté automatiquement
    score             INTEGER NOT NULL,               -- points du contrôle automatique
    reasons           JSONB NOT NULL DEFAULT '[]',
    investigation_id  UUID REFERENCES investigations(investigation_id) ON DELETE SET NULL,
    history           JSONB NOT NULL DEFAULT '[]',    -- décisions : [{at, decision, comment}]
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at        TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_reviews_alerts ON payment_reviews (status, score DESC) WHERE is_alert;
