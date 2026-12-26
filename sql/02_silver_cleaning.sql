-- Silver cleaning: bronze text -> typed, deduped, validated facts.
-- Same rules as src/etl.py, written in SQL for Synapse/Fabric.
-- TRY_CAST returns NULL instead of failing the whole load on one
-- bad value, which is what I want here: reject the row, keep going.

-- Clean sales -------------------------------------------------------
-- 1) Log the rejects first, with reasons.
INSERT INTO audit.rejected_rows (source_table, record_key, reject_reason)
SELECT 'bronze.sales_raw', sale_id,
       CASE
           WHEN sale_id IS NULL OR LTRIM(RTRIM(sale_id)) = '' THEN 'missing key field'
           WHEN product_id IS NULL OR LTRIM(RTRIM(product_id)) = '' THEN 'missing key field'
           WHEN store_id IS NULL OR LTRIM(RTRIM(store_id)) = '' THEN 'missing key field'
           WHEN TRY_CAST(quantity AS INT) IS NULL THEN 'bad numeric value'
           WHEN TRY_CAST(unit_price AS DECIMAL(10,2)) IS NULL THEN 'bad numeric value'
           ELSE 'value out of range'
       END
FROM bronze.sales_raw
WHERE sale_id IS NULL OR LTRIM(RTRIM(sale_id)) = ''
   OR product_id IS NULL OR LTRIM(RTRIM(product_id)) = ''
   OR store_id IS NULL OR LTRIM(RTRIM(store_id)) = ''
   OR TRY_CAST(quantity AS INT) IS NULL
   OR TRY_CAST(unit_price AS DECIMAL(10,2)) IS NULL
   OR TRY_CAST(quantity AS INT) <= 0
   OR TRY_CAST(unit_price AS DECIMAL(10,2)) < 0
   OR TRY_CAST(discount_pct AS DECIMAL(5,2)) NOT BETWEEN 0 AND 100;
GO

-- 2) Load the good rows, deduped on sale_id (first copy wins).
--    ROW_NUMBER is the part I had to practise: partition by the key,
--    keep row 1.
INSERT INTO silver.fact_sales
    (sale_id, sale_date, store_id, product_id, quantity,
     unit_price, discount_pct, revenue)
SELECT sale_id, sale_date, store_id, product_id, quantity,
       unit_price, discount_pct,
       ROUND(quantity * unit_price * (1 - discount_pct / 100.0), 2)
FROM (
    SELECT
        LTRIM(RTRIM(sale_id))                    AS sale_id,
        TRY_CAST(sale_date AS DATE)              AS sale_date,
        LTRIM(RTRIM(store_id))                   AS store_id,
        LTRIM(RTRIM(product_id))                 AS product_id,
        TRY_CAST(quantity AS INT)                AS quantity,
        TRY_CAST(unit_price AS DECIMAL(10,2))    AS unit_price,
        COALESCE(TRY_CAST(discount_pct AS DECIMAL(5,2)), 0) AS discount_pct,
        ROW_NUMBER() OVER (
            PARTITION BY LTRIM(RTRIM(sale_id))
            ORDER BY _loaded_at
        ) AS rn
    FROM bronze.sales_raw
    WHERE LTRIM(RTRIM(ISNULL(sale_id, ''))) <> ''
      AND LTRIM(RTRIM(ISNULL(product_id, ''))) <> ''
      AND LTRIM(RTRIM(ISNULL(store_id, ''))) <> ''
      AND TRY_CAST(quantity AS INT) > 0
      AND TRY_CAST(unit_price AS DECIMAL(10,2)) >= 0
      AND COALESCE(TRY_CAST(discount_pct AS DECIMAL(5,2)), 0) BETWEEN 0 AND 100
      AND TRY_CAST(sale_date AS DATE) IS NOT NULL
) deduped
WHERE rn = 1
  AND NOT EXISTS (
      SELECT 1 FROM silver.fact_sales existing
      WHERE existing.sale_id = deduped.sale_id
  );
GO

-- Clean inventory ---------------------------------------------------
INSERT INTO audit.rejected_rows (source_table, record_key, reject_reason)
SELECT 'bronze.inventory_raw',
       CONCAT(store_id, '-', product_id),
       'value out of range'
FROM bronze.inventory_raw
WHERE TRY_CAST(on_hand AS INT) IS NULL
   OR TRY_CAST(on_hand AS INT) < 0
   OR TRY_CAST(reorder_point AS INT) < 0
   OR TRY_CAST(lead_time_days AS INT) <= 0;
GO

INSERT INTO silver.fact_inventory_snapshot
    (snapshot_date, store_id, product_id, on_hand, reorder_point, lead_time_days)
SELECT
    TRY_CAST(snapshot_date AS DATE),
    LTRIM(RTRIM(store_id)),
    LTRIM(RTRIM(product_id)),
    TRY_CAST(on_hand AS INT),
    TRY_CAST(reorder_point AS INT),
    TRY_CAST(lead_time_days AS INT)
FROM bronze.inventory_raw
WHERE TRY_CAST(snapshot_date AS DATE) IS NOT NULL
  AND TRY_CAST(on_hand AS INT) >= 0
  AND TRY_CAST(reorder_point AS INT) >= 0
  AND TRY_CAST(lead_time_days AS INT) > 0;
GO
