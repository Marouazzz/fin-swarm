-- 1. Accounts (senders & receivers from S-FFSD)
CREATE TABLE IF NOT EXISTS accounts (
    account_id      VARCHAR(64) PRIMARY KEY,
    account_type    VARCHAR(16) NOT NULL CHECK (account_type IN ('source', 'target', 'both')),
    risk_score      DOUBLE PRECISION DEFAULT 0.0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- 2. Transactions (loaded from S-FFSD.csv)
CREATE TABLE IF NOT EXISTS transactions (
    tx_id           BIGSERIAL PRIMARY KEY,
    time_step       INTEGER NOT NULL,
    source_id       VARCHAR(64) NOT NULL REFERENCES accounts(account_id),
    target_id       VARCHAR(64) NOT NULL REFERENCES accounts(account_id),
    amount          DOUBLE PRECISION NOT NULL,
    location        VARCHAR(64) NOT NULL,
    tx_type         VARCHAR(64) NOT NULL,
    label           SMALLINT NOT NULL DEFAULT 2 CHECK (label IN (0, 1, 2)),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tx_source   ON transactions(source_id);
CREATE INDEX IF NOT EXISTS idx_tx_target   ON transactions(target_id);
CREATE INDEX IF NOT EXISTS idx_tx_location ON transactions(location);
CREATE INDEX IF NOT EXISTS idx_tx_type     ON transactions(tx_type);
CREATE INDEX IF NOT EXISTS idx_tx_time     ON transactions(time_step);

-- 3. Investigations
CREATE TABLE IF NOT EXISTS investigations (
    investigation_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    target_tx_id        BIGINT NOT NULL REFERENCES transactions(tx_id),
    target_account_id   VARCHAR(64) NOT NULL REFERENCES accounts(account_id),
    status              VARCHAR(24) NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    gnn_score           DOUBLE PRECISION,
    risk_level          VARCHAR(16) CHECK (risk_level IN ('low', 'medium', 'high', 'critical')),
    cycle_count         INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    completed_at        TIMESTAMPTZ
);

-- 4. Agent Findings (Shared Blackboard)
CREATE TABLE IF NOT EXISTS agent_findings (
    finding_id          BIGSERIAL PRIMARY KEY,
    investigation_id    UUID NOT NULL REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    agent_name          VARCHAR(64) NOT NULL,
    agent_group         VARCHAR(32) NOT NULL,
    summary             TEXT NOT NULL,
    confidence          DOUBLE PRECISION CHECK (confidence >= 0.0 AND confidence <= 1.0),
    evidence_refs       JSONB NOT NULL DEFAULT '[]',
    contradictions      JSONB NOT NULL DEFAULT '[]',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_findings_inv ON agent_findings(investigation_id);

-- 5. Historical Cases
CREATE TABLE IF NOT EXISTS historical_cases (
    case_id             BIGSERIAL PRIMARY KEY,
    tx_id               BIGINT NOT NULL REFERENCES transactions(tx_id),
    pattern_summary     TEXT NOT NULL,
    outcome             VARCHAR(32) NOT NULL CHECK (outcome IN ('confirmed_fraud', 'false_positive', 'legitimate')),
    similarity_tags     JSONB NOT NULL DEFAULT '[]',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

-- 6. Audit Events
CREATE TABLE IF NOT EXISTS audit_events (
    event_id            BIGSERIAL PRIMARY KEY,
    investigation_id    UUID NOT NULL REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    actor               VARCHAR(64) NOT NULL,
    action              VARCHAR(64) NOT NULL,
    details             JSONB NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_inv ON audit_events(investigation_id, created_at);

-- 7. Final Reports
CREATE TABLE IF NOT EXISTS final_reports (
    report_id           BIGSERIAL PRIMARY KEY,
    investigation_id    UUID UNIQUE NOT NULL REFERENCES investigations(investigation_id) ON DELETE CASCADE,
    risk_assessment     VARCHAR(16) NOT NULL,
    financial_impact    JSONB NOT NULL DEFAULT '{}',
    contradictions      JSONB NOT NULL DEFAULT '[]',
    open_questions      JSONB NOT NULL DEFAULT '[]',
    next_steps          TEXT NOT NULL,
    report_body         JSONB NOT NULL DEFAULT '{}',
    created_at          TIMESTAMPTZ DEFAULT NOW()
);
