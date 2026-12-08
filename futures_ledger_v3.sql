-- Additive schema only; no activation, grants, or historical trade migration.
BEGIN;
CREATE TABLE IF NOT EXISTS public.paper_trade_futures_v3 (
 LIKE public.paper_trade_fresh_v2 INCLUDING ALL,
 market text NOT NULL DEFAULT 'BINANCE_USDT_M_PERPETUAL'
 CHECK (market='BINANCE_USDT_M_PERPETUAL'),
 CHECK (payload->>'market' IS NOT NULL AND payload->>'market'=market)
);
CREATE TABLE IF NOT EXISTS public.paper_scan_checkpoint_futures_v3 (
 LIKE public.paper_scan_checkpoint_fresh_v2 INCLUDING ALL,
 market text NOT NULL DEFAULT 'BINANCE_USDT_M_PERPETUAL'
 CHECK (market='BINANCE_USDT_M_PERPETUAL')
);
ALTER TABLE public.paper_trade_futures_v3 ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.paper_scan_checkpoint_futures_v3 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.paper_trade_futures_v3, public.paper_scan_checkpoint_futures_v3 FROM PUBLIC, anon, authenticated;
COMMIT;
