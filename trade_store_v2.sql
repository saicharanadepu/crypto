-- Shadow schema only. Do not switch production readers until parity is verified.
CREATE TABLE IF NOT EXISTS paper_trade_v2 (
 setup_id text PRIMARY KEY,
 asset text NOT NULL,
 timeframe text NOT NULL,
 strategy text NOT NULL,
 side text NOT NULL CHECK (side IN ('Long','Short')),
 mode text NOT NULL,
 status text NOT NULL,
 filled boolean NOT NULL,
 signal_close bigint NOT NULL,
 revision bigint NOT NULL DEFAULT 0,
 payload jsonb NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS paper_trade_v2_lookup
 ON paper_trade_v2(asset,timeframe,side,status);
CREATE INDEX IF NOT EXISTS paper_trade_v2_history
 ON paper_trade_v2(asset,signal_close DESC);
-- Audit historical duplicates before enabling this constraint.
-- Existing strategy logic allows only one pending strategy regardless of side.
-- CREATE UNIQUE INDEX paper_trade_v2_active_unique ON paper_trade_v2
-- (asset,timeframe,strategy) WHERE mode='Forward paper' AND status='PENDING';
ALTER TABLE paper_trade_v2 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON paper_trade_v2 FROM PUBLIC;
-- Backend service only; configure explicit least-privilege roles before deployment.
