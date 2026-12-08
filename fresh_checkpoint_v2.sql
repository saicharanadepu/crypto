BEGIN;
CREATE TABLE IF NOT EXISTS public.paper_scan_checkpoint_fresh_v2 (
 asset text NOT NULL CHECK (asset IN ('BTC','ETH','SOL','ZEC')),
 timeframe text NOT NULL CHECK (timeframe IN ('1M','3M','5M','15M','30M','1H','4H','6H','12H','1D','1W')),
 activation_epoch bigint NOT NULL CHECK (activation_epoch > 0),
 last_closed_epoch bigint NOT NULL,
 revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(asset,timeframe),
 CHECK(last_closed_epoch >= activation_epoch)
);
ALTER TABLE public.paper_scan_checkpoint_fresh_v2 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.paper_scan_checkpoint_fresh_v2 FROM PUBLIC, anon, authenticated;
-- Initialize only at approved activation. Advance checkpoints and trade changes
-- in one transaction with revision checks. No historical signal backfill.
COMMIT;
