-- Warehouse DDL for Synapse dedicated SQL pool / Fabric warehouse.
-- I kept three schemas matching the medallion layers so it is always
-- clear how clean a table is: bronze (raw), silver (cleaned),
-- gold (ready for Power BI).

CREATE SCHEMA bronze;
GO
CREATE SCHEMA silver;
GO
CREATE SCHEMA gold;
GO
CREATE SCHEMA audit;
GO

-- Bronze: exactly as landed, everything as text, nothing filtered.
CREATE TABLE bronze.sales_raw (
    sale_id      VARCHAR(20)  NULL,
    sale_date    VARCHAR(10)  NULL,
    store_id     VARCHAR(10)  NULL,
    product_id   VARCHAR(10)  NULL,
    quantity     VARCHAR(10)  NULL,
    unit_price   VARCHAR(15)  NULL,
    discount_pct VARCHAR(10)  NULL,
    _loaded_at   DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE bronze.inventory_raw (
    snapshot_date  VARCHAR(10) NULL,
    store_id       VARCHAR(10) NULL,
    product_id     VARCHAR(10) NULL,
    on_hand        VARCHAR(10) NULL,
    reorder_point  VARCHAR(10) NULL,
    lead_time_days VARCHAR(10) NULL,
    _loaded_at     DATETIME2   NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

-- Dimensions (small, loaded once, refreshed when master data changes).
CREATE TABLE silver.dim_product (
    product_id   VARCHAR(10)  NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    category     VARCHAR(50)  NOT NULL,
    cost_price   DECIMAL(10,2) NOT NULL,
    list_price   DECIMAL(10,2) NOT NULL
);
GO

CREATE TABLE silver.dim_store (
    store_id   VARCHAR(10) NOT NULL,
    store_name VARCHAR(100) NOT NULL,
    city       VARCHAR(50)  NOT NULL,
    region     VARCHAR(50)  NOT NULL
);
GO

-- Silver facts: typed, deduped, validated.
CREATE TABLE silver.fact_sales (
    sale_id      VARCHAR(20)   NOT NULL,
    sale_date    DATE          NOT NULL,
    store_id     VARCHAR(10)   NOT NULL,
    product_id   VARCHAR(10)   NOT NULL,
    quantity     INT           NOT NULL,
    unit_price   DECIMAL(10,2) NOT NULL,
    discount_pct DECIMAL(5,2)  NOT NULL,
    revenue      DECIMAL(12,2) NOT NULL
);
GO

CREATE TABLE silver.fact_inventory_snapshot (
    snapshot_date  DATE        NOT NULL,
    store_id       VARCHAR(10) NOT NULL,
    product_id     VARCHAR(10) NOT NULL,
    on_hand        INT         NOT NULL,
    reorder_point  INT         NOT NULL,
    lead_time_days INT         NOT NULL
);
GO

-- Rejects are kept with a reason instead of being dropped silently.
CREATE TABLE audit.rejected_rows (
    source_table  VARCHAR(50)  NOT NULL,
    record_key    VARCHAR(50)  NULL,
    reject_reason VARCHAR(100) NOT NULL,
    rejected_at   DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE audit.pipeline_runs (
    pipeline_name VARCHAR(100) NOT NULL,
    run_date      DATE         NOT NULL,
    status        VARCHAR(20)  NOT NULL,
    recorded_at   DATETIME2    NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

-- Gold marts: what Power BI reads.
CREATE TABLE gold.mart_daily_sales (
    sale_date DATE          NOT NULL,
    store_id  VARCHAR(10)   NOT NULL,
    orders    INT           NOT NULL,
    units     INT           NOT NULL,
    revenue   DECIMAL(12,2) NOT NULL
);
GO

CREATE TABLE gold.mart_inventory_health (
    snapshot_date   DATE         NOT NULL,
    store_id        VARCHAR(10)  NOT NULL,
    product_id      VARCHAR(10)  NOT NULL,
    on_hand         INT          NOT NULL,
    reorder_point   INT          NOT NULL,
    lead_time_days  INT          NOT NULL,
    avg_daily_units DECIMAL(10,2) NOT NULL,
    days_of_cover   DECIMAL(10,1) NULL,
    stockout_risk   BIT          NOT NULL
);
GO
