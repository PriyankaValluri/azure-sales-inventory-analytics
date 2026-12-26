# Runbook

How I run this project, locally and on Azure, and what I check when
something looks wrong.

## Run locally (no Azure needed)

```bash
python3 src/run_demo.py
python3 -m unittest discover tests
```

The demo reads `sample_data/`, runs bronze -> silver -> gold, and
prints the marts and KPIs. If the numbers change after I edit code,
the tests usually tell me why.

## Deploy on Azure (my checklist)

1. Create a resource group, a storage account with hierarchical
   namespace enabled (ADLS Gen2), and containers: `landing`,
   `bronze`, `silver`, `gold`.
2. Create an Azure Data Factory and a Synapse workspace (or a Fabric
   workspace with a warehouse). Keep everything in one region.
3. In Data Factory, create linked services for ADLS Gen2 and the SQL
   warehouse using managed identity. No keys in code or JSON.
4. Create datasets matching the names used in `adf/*.json`
   (`ds_sales_landing_csv`, `ds_sales_bronze_parquet`, and so on),
   then import the three pipeline JSON files.
5. Run `sql/01_ddl.sql` in the warehouse, load `dim_product` and
   `dim_store`, then upload the sample CSVs to the landing container
   under `landing/sales/yyyy/MM/dd/` and `landing/inventory/...`.
6. Trigger `pl_ingest_sales` and `pl_ingest_inventory`, then
   `pl_transform_to_gold` with the same `run_date`.
7. Run `sql/04_data_quality.sql`. Every problem count should be 0
   and the revenue reconciliation difference should be 0.
8. Connect Power BI to `gold.mart_daily_sales`,
   `gold.mart_inventory_health`, and `gold.vw_kpis`.

Honest note: I have written and reviewed these definitions and SQL,
and the same logic runs locally in Python, but I have not run this
exact set live in an Azure subscription yet. That is on my list.

## Daily schedule (when deployed)

- 06:00 - ingest sales and inventory for yesterday
- 06:15 - transform to gold and run quality checks
- Power BI dataset refresh after the transform succeeds

## When something breaks

| Symptom | First thing I check |
| --- | --- |
| Ingest copy fails | Landing folder path and file name for that `run_date` |
| Silver row count drops | `audit.rejected_rows` grouped by reason |
| Gold revenue does not match silver | Reconciliation query in `sql/04_data_quality.sql` |
| Stock-out flags look wrong | Avg daily units window and lead times in the snapshot |
| Dashboard is stale | Pipeline run status in `audit.pipeline_runs`, then Power BI refresh history |

## Re-running a day

The silver load skips sale ids that already exist, so re-running the
same `run_date` does not double-count sales. Gold marts rebuild fully,
which is fine at this size.
