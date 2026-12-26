-- Gold marts for Power BI. Full rebuild each run is fine at this
-- size; with real volumes I would switch to incremental merges.

-- Daily sales by store ----------------------------------------------
DELETE FROM gold.mart_daily_sales;
GO

INSERT INTO gold.mart_daily_sales (sale_date, store_id, orders, units, revenue)
SELECT
    sale_date,
    store_id,
    COUNT(*)        AS orders,
    SUM(quantity)   AS units,
    SUM(revenue)    AS revenue
FROM silver.fact_sales
GROUP BY sale_date, store_id;
GO

-- Inventory health with stock-out risk -------------------------------
-- Latest snapshot per store/product, joined to average daily sales.
-- Risk = at/below reorder point OR days of cover shorter than the
-- supplier lead time. Using only the reorder point missed a case in
-- my sample data where stock looked fine but sold too fast.
DELETE FROM gold.mart_inventory_health;
GO

WITH latest_snapshot AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY store_id, product_id
               ORDER BY snapshot_date DESC
           ) AS rn
    FROM silver.fact_inventory_snapshot
),
avg_daily AS (
    SELECT
        store_id,
        product_id,
        CAST(SUM(quantity) AS DECIMAL(10,2))
            / NULLIF(COUNT(DISTINCT sale_date), 0) AS avg_daily_units
    FROM silver.fact_sales
    GROUP BY store_id, product_id
)
INSERT INTO gold.mart_inventory_health
    (snapshot_date, store_id, product_id, on_hand, reorder_point,
     lead_time_days, avg_daily_units, days_of_cover, stockout_risk)
SELECT
    s.snapshot_date,
    s.store_id,
    s.product_id,
    s.on_hand,
    s.reorder_point,
    s.lead_time_days,
    COALESCE(a.avg_daily_units, 0),
    CASE WHEN COALESCE(a.avg_daily_units, 0) > 0
         THEN CAST(s.on_hand / a.avg_daily_units AS DECIMAL(10,1))
         ELSE NULL END,
    CASE
        WHEN s.on_hand <= s.reorder_point THEN 1
        WHEN COALESCE(a.avg_daily_units, 0) > 0
             AND s.on_hand / a.avg_daily_units < s.lead_time_days THEN 1
        ELSE 0
    END
FROM latest_snapshot s
LEFT JOIN avg_daily a
    ON a.store_id = s.store_id
   AND a.product_id = s.product_id
WHERE s.rn = 1;
GO

-- KPI view for the Power BI cards ------------------------------------
CREATE OR ALTER VIEW gold.vw_kpis AS
SELECT
    SUM(f.revenue)                                   AS total_revenue,
    COUNT(*)                                         AS orders,
    SUM(f.quantity)                                  AS units_sold,
    SUM(f.revenue) / NULLIF(COUNT(*), 0)             AS average_order_value,
    (SUM(f.revenue) - SUM(f.quantity * p.cost_price))
        / NULLIF(SUM(f.revenue), 0) * 100            AS gross_margin_pct
FROM silver.fact_sales f
JOIN silver.dim_product p
    ON p.product_id = f.product_id;
GO
