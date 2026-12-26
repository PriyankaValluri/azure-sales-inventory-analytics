-- Date dimension for the sales and inventory warehouse.
-- Generates one row per day so reports can filter by month, quarter,
-- weekday, and weekend without repeating date logic in every query.

CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key        INT          NOT NULL,  -- YYYYMMDD
    full_date       DATE         NOT NULL,
    day_of_month    INT          NOT NULL,
    day_name        VARCHAR(20)  NOT NULL,
    day_of_week     INT          NOT NULL,  -- 1 = Monday
    is_weekend      BIT          NOT NULL,
    week_of_year    INT          NOT NULL,
    month_number    INT          NOT NULL,
    month_name      VARCHAR(20)  NOT NULL,
    quarter_number  INT          NOT NULL,
    year_number     INT          NOT NULL,
    year_month      CHAR(7)      NOT NULL   -- YYYY-MM
);

-- Example load for 2024-2027. Adjust the range before running in Synapse/Fabric.
-- INSERT INTO gold.dim_date
-- SELECT
--     CAST(FORMAT(d, 'yyyyMMdd') AS INT),
--     d,
--     DAY(d),
--     DATENAME(WEEKDAY, d),
--     DATEPART(WEEKDAY, d),
--     CASE WHEN DATEPART(WEEKDAY, d) IN (1, 7) THEN 1 ELSE 0 END,
--     DATEPART(WEEK, d),
--     MONTH(d),
--     DATENAME(MONTH, d),
--     DATEPART(QUARTER, d),
--     YEAR(d),
--     FORMAT(d, 'yyyy-MM')
-- FROM (SELECT DATEADD(DAY, value, '2024-01-01') AS d
--       FROM GENERATE_SERIES(0, 1460)) AS dates;
