BEGIN;
DO $$
DECLARE tbl text; c record;
BEGIN
 FOREACH tbl IN ARRAY ARRAY['paper_trade_futures_v3','paper_scan_checkpoint_futures_v3'] LOOP
  FOR c IN SELECT conname FROM pg_constraint
    WHERE conrelid=to_regclass('public.'||tbl) AND contype='c'
      AND pg_get_constraintdef(oid) LIKE '%timeframe = ANY%'
  LOOP
   EXECUTE format('ALTER TABLE public.%I DROP CONSTRAINT %I',tbl,c.conname);
  END LOOP;
  EXECUTE format('ALTER TABLE public.%I ADD CONSTRAINT %I CHECK (timeframe IN (''1M'',''3M'',''5M'',''15M'',''30M'',''1H'',''4H'',''6H'',''12H'',''1D'',''1W''))',tbl,tbl||'_timeframe_allowed');
 END LOOP;
END $$;
COMMIT;
