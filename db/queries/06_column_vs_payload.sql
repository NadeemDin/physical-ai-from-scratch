-- Rows where a typed column disagrees with the same key in payload.
-- Should be 0; anything else means a column-mapping bug in ingest.
SELECT count(*) AS mismatches
FROM readings
WHERE (payload->>'duty')::smallint   IS DISTINCT FROM duty
   OR (payload->>'rpm')::integer     IS DISTINCT FROM rpm
   OR (payload->>'current_ma')::real IS DISTINCT FROM current_ma;