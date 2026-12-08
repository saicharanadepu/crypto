-- Draft additive schema; no production activation or public grants.
BEGIN;
CREATE TABLE IF NOT EXISTS public.futures_paper_configuration (
 symbol text PRIMARY KEY CHECK (symbol ~ '^[A-Z0-9]{1,30}USDT$' AND symbol NOT IN ('BTCUSDT','ETHUSDT','ZECUSDT','XAUUSDT','XAUTUSDT')),
 enabled boolean NOT NULL DEFAULT false,
 revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
 enabled_at timestamptz,
 updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK (NOT enabled OR enabled_at IS NOT NULL)
);
ALTER TABLE public.futures_paper_configuration ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.futures_paper_configuration FROM PUBLIC, anon, authenticated;
COMMIT;
