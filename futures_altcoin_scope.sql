-- Apply only after futures_ledger_v3.sql. Legacy tables remain unchanged.
BEGIN;
DO $$
DECLARE tbl text; c record;
BEGIN
 FOREACH tbl IN ARRAY ARRAY['paper_trade_futures_v3','paper_scan_checkpoint_futures_v3'] LOOP
  FOR c IN SELECT conname FROM pg_constraint
    WHERE conrelid=to_regclass('public.'||tbl) AND contype='c'
    AND pg_get_constraintdef(oid) LIKE '%asset = ANY%'
  LOOP
   EXECUTE format('ALTER TABLE public.%I DROP CONSTRAINT %I',tbl,c.conname);
  END LOOP;
  EXECUTE format('ALTER TABLE public.%I ADD CONSTRAINT %I CHECK (asset ~ %L)',tbl,tbl||'_asset_format', '^[A-Z0-9]{1,30}$');
 END LOOP;
END $$;
COMMIT;
