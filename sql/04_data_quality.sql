-- Data quality checks. Each query should return 0 problems.
-- I run these after the gold build; a non-zero result means stop
-- and look before anyone trusts the dashboard.

-- 1) Duplicate sale ids in silver
SELECT 'duplicate_sale_id' AS check_name, COUNT(*) AS problem_rows
FROM (
    SELECT sale_id
    FROM silver.fact_sales
    GROUP BY sale_id
    HAVING COUNT(*) > 1
) duplicates;

-- 2) Sales pointing at products or stores that do not exist
SELECT 'orphan_product' AS check_name, COUNT(*) AS problem_rows
FROM silver.fact_sales f
LEFT JOIN silver.dim_product p ON p.product_id = f.product_id
WHERE p.product_id IS NULL;

SELECT 'orphan_store' AS check_name, COUNT(*) AS problem_rows
FROM silver.fact_sales f
LEFT JOIN silver.dim_store s ON s.store_id = f.store_id
WHERE s.store_id IS NULL;

-- 3) Impossible values that should have been rejected in silver
SELECT 'negative_or_zero_quantity' AS check_name, COUNT(*) AS problem_rows
FROM silver.fact_sales
WHERE quantity <= 0 OR unit_price < 0 OR revenue < 0;

SELECT 'negative_stock' AS check_name, COUNT(*) AS problem_rows
FROM silver.fact_inventory_snapshot
WHERE on_hand < 0;

-- 4) Freshness: is the latest sale date recent?
SELECT 'latest_sale_date' AS check_name,
       MAX(sale_date) AS latest_date,
       DATEDIFF(DAY, MAX(sale_date), CAST(SYSUTCDATETIME() AS DATE)) AS days_old
FROM silver.fact_sales;

-- 5) Reconciliation: gold revenue must match silver revenue
SELECT 'revenue_reconciliation' AS check_name,
       (SELECT SUM(revenue) FROM silver.fact_sales)  AS silver_revenue,
       (SELECT SUM(revenue) FROM gold.mart_daily_sales) AS gold_revenue,
       (SELECT SUM(revenue) FROM silver.fact_sales)
           - (SELECT SUM(revenue) FROM gold.mart_daily_sales) AS difference;

-- 6) Reject summary for the runbook / scorecard
SELECT source_table, reject_reason, COUNT(*) AS rejected_rows
FROM audit.rejected_rows
GROUP BY source_table, reject_reason
ORDER BY source_table, reject_reason;
