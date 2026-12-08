BEGIN TRANSACTION READ ONLY;
SELECT asset,timeframe,
       count(*) AS total_rows,
       count(*) FILTER (WHERE payload->>'market' IS DISTINCT FROM 'BINANCE_USDT_M_PERPETUAL') AS missing_or_wrong_market,
       count(*) FILTER (WHERE payload->>'contract' IS DISTINCT FROM asset || 'USDT') AS missing_or_wrong_contract,
       count(*) FILTER (WHERE coalesce(payload->>'execution_source','') ILIKE '%bitstamp%') AS spot_source_rows,
       count(*) FILTER (WHERE payload->>'status' IN ('SL','TP2','TP3','EXPIRED') AND coalesce(payload->>'execution_source','')='') AS closed_without_source
FROM public.paper_trade_futures_v3
GROUP BY asset,timeframe
ORDER BY asset,timeframe;
ROLLBACK;
