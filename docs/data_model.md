# Data Model

Simple star schema. Two fact tables, because sales and inventory behave
differently: a sale happens once, inventory is a snapshot of a moment.
Mixing them into one fact was my first design and it got messy fast, so
I split them and share the same dimensions.

## Dimensions

### dim_product
| Column | Type | Notes |
| --- | --- | --- |
| product_id | VARCHAR(10) | Primary key, e.g. P001 |
| product_name | VARCHAR(100) | |
| category | VARCHAR(50) | Electronics, Grocery, ... |
| cost_price | DECIMAL(10,2) | Used for gross margin |
| list_price | DECIMAL(10,2) | Before discounts |

### dim_store
| Column | Type | Notes |
| --- | --- | --- |
| store_id | VARCHAR(10) | Primary key, e.g. S01 |
| store_name | VARCHAR(100) | |
| city | VARCHAR(50) | |
| region | VARCHAR(50) | For regional rollups in Power BI |

## Facts

### fact_sales (silver)
One row per sale line. Grain: `sale_id`.

| Column | Type | Notes |
| --- | --- | --- |
| sale_id | VARCHAR(20) | Deduped, unique |
| sale_date | DATE | |
| store_id | VARCHAR(10) | FK to dim_store |
| product_id | VARCHAR(10) | FK to dim_product |
| quantity | INT | Always > 0 after cleaning |
| unit_price | DECIMAL(10,2) | Price actually charged before discount |
| discount_pct | DECIMAL(5,2) | 0 to 100 |
| revenue | DECIMAL(12,2) | quantity * unit_price * (1 - discount_pct/100) |

### fact_inventory_snapshot (silver)
One row per store, product, and snapshot date. Grain:
`snapshot_date + store_id + product_id`. Keeping every snapshot (not
just the latest) lets me look at how stock moved over time.

| Column | Type | Notes |
| --- | --- | --- |
| snapshot_date | DATE | |
| store_id | VARCHAR(10) | FK to dim_store |
| product_id | VARCHAR(10) | FK to dim_product |
| on_hand | INT | Units in stock, never negative after cleaning |
| reorder_point | INT | Order more when stock hits this level |
| lead_time_days | INT | Days the supplier needs to deliver |

## Gold marts

### mart_daily_sales
Grain: `sale_date + store_id`. Orders, units, revenue. This is the
table behind the sales trend chart in Power BI.

### mart_inventory_health
Grain: `store_id + product_id` (latest snapshot only). Adds
`avg_daily_units`, `days_of_cover` (on_hand / avg daily units), and
`stockout_risk`. Risk is true when stock is at or below the reorder
point, or when days of cover is shorter than the lead time.

## Relationships

```text
dim_store   1 ----< fact_sales >---- 1  dim_product
dim_store   1 ----< fact_inventory_snapshot >---- 1  dim_product
fact_sales  ---->  mart_daily_sales        (aggregated)
fact_inventory_snapshot + fact_sales ----> mart_inventory_health
```

## Decisions I made while learning

- Revenue is calculated once in silver and reused everywhere, so the
  dashboard and the SQL checks can never disagree on the formula.
- Rejected rows go to `audit.rejected_rows` with a reason. Deleting
  bad rows without a trace made debugging painful in an earlier
  project, so I do not do that anymore.
- No date dimension yet. With four days of sample data it felt like
  extra work; for a real report with fiscal calendars I would add one.
