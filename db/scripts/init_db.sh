#!/bin/bash
set -e

CSV_PATH="${SFFSD_CSV_PATH:-/data/S-FFSD.csv}"

if [ ! -f "$CSV_PATH" ]; then
  echo "S-FFSD.csv not found at $CSV_PATH, skipping seed."
  exit 0
fi

echo "Loading S-FFSD data from $CSV_PATH into PostgreSQL..."

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
  CREATE TEMP TABLE raw_sffsd (
    time_step INTEGER,
    source_id VARCHAR(64),
    target_id VARCHAR(64),
    amount    DOUBLE PRECISION,
    location  VARCHAR(64),
    tx_type   VARCHAR(64),
    label     SMALLINT
  );

  \copy raw_sffsd(time_step, source_id, target_id, amount, location, tx_type, label) FROM '$CSV_PATH' WITH (FORMAT csv, HEADER true);

  INSERT INTO accounts (account_id, account_type)
  SELECT account_id,
         CASE
           WHEN bool_or(role = 'source') AND bool_or(role = 'target') THEN 'both'
           WHEN bool_or(role = 'source') THEN 'source'
           ELSE 'target'
         END
  FROM (
    SELECT source_id AS account_id, 'source' AS role FROM raw_sffsd
    UNION ALL
    SELECT target_id AS account_id, 'target' AS role FROM raw_sffsd
  ) sub
  GROUP BY account_id
  ON CONFLICT (account_id) DO NOTHING;

  INSERT INTO transactions (time_step, source_id, target_id, amount, location, tx_type, label)
  SELECT time_step, source_id, target_id, amount, location, tx_type, label
  FROM raw_sffsd;

  INSERT INTO historical_cases (tx_id, pattern_summary, outcome)
  SELECT
    tx_id,
    'S-FFSD ' || tx_type || ' of ' || amount || ' at ' || location,
    CASE WHEN label = 1 THEN 'confirmed_fraud' ELSE 'legitimate' END
  FROM transactions
  WHERE label IN (0, 1)
  LIMIT 1000;
EOSQL

echo "S-FFSD seed complete!"