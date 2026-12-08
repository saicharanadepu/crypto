-- Additive migration; preserve paper_trade_v2 as legacy evidence.
BEGIN;
CREATE TABLE IF NOT EXISTS public.paper_trade_fresh_v2 (
 setup_id text PRIMARY KEY,
 asset text NOT NULL CHECK (asset IN ('BTC','ETH','SOL','ZEC')),
 timeframe text NOT NULL CHECK (timeframe IN ('1M','3M','5M','15M','30M','1H','4H','6H','12H','1D','1W')),
 strategy text NOT NULL CHECK (length(trim(strategy))>0),
 side text NOT NULL CHECK (side IN ('Long','Short')),
 mode text NOT NULL,
 status text NOT NULL,
 filled boolean NOT NULL,
 signal_close bigint NOT NULL,
 revision bigint NOT NULL DEFAULT 0,
 payload jsonb NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS paper_trade_fresh_v2_active_unique
 ON public.paper_trade_fresh_v2(asset,timeframe,split_part(strategy,' ',1))
 WHERE mode='Forward paper' AND status='PENDING';
CREATE INDEX IF NOT EXISTS paper_trade_fresh_v2_lookup
 ON public.paper_trade_fresh_v2(asset,timeframe,side,status);
ALTER TABLE public.paper_trade_fresh_v2 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.paper_trade_fresh_v2 FROM PUBLIC, anon, authenticated;
-- No production grants or cutover here. Configure dedicated worker separately.
COMMIT;
