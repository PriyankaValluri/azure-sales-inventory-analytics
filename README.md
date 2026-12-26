# Sales and Inventory Analytics on Azure

A small end-to-end data project I built while learning data
engineering, with AI assistance. Most of my practice has been on GCP,
so I wanted one honest Azure project: take daily sales and inventory
files, clean them in layers, and answer two simple questions — what
sold, and what is about to run out of stock?

The data is synthetic and small on purpose, so I can check every
number by hand. The Azure parts (Data Factory pipelines, warehouse
SQL) are definitions I wrote and reviewed; the same logic also runs
locally in Python, so anyone can try the project without an Azure
account.

## What I wanted to learn

- How Azure Data Factory pipelines, datasets, and linked services fit
  together
- The medallion pattern (bronze, silver, gold) on ADLS Gen2
- Warehouse SQL in Synapse/Fabric: cleaning, deduping, marts, checks
- Inventory thinking: reorder points, lead time, days of cover
- KPI formulas I can defend: revenue, margin, sell-through

## Architecture

```mermaid
flowchart LR
    A[Daily sales CSV] --> D[Azure Data Factory<br/>ingest pipelines]
    B[Inventory snapshot CSV] --> D
    C[Product and store<br/>master data] --> D
    D --> E[(ADLS Gen2<br/>bronze: raw files)]
    E --> F[Silver: cleaned, typed,<br/>deduped, rejects logged]
    F --> G[(Synapse / Fabric<br/>warehouse)]
    G --> H[Gold marts:<br/>daily sales, inventory health]
    H --> I[Power BI dashboard]
    F --> J[Data quality checks]
    H --> J
```

## How the data flows

1. **Ingest.** `adf/ingest_sales_pipeline.json` and
   `adf/ingest_inventory_pipeline.json` copy the day's files into the
   bronze container, partitioned by date. Nothing is changed yet.
2. **Clean (silver).** `sql/02_silver_cleaning.sql` trims, types, and
   dedupes the rows. Bad rows go to `audit.rejected_rows` with a
   reason instead of disappearing. Revenue is calculated here, once.
3. **Build marts (gold).** `sql/03_gold_marts.sql` builds daily sales
   by store and an inventory health table with a stock-out risk flag.
4. **Check.** `sql/04_data_quality.sql` looks for duplicates, orphan
   keys, impossible values, stale data, and revenue mismatch between
   silver and gold.
5. **Report.** Power BI reads the gold marts and the KPI view.

The local Python version in `src/` does the same steps on CSV files:
`etl.py` for the layers, `kpis.py` for the formulas, `run_demo.py`
to run it.

## Tech stack

Azure Data Factory, ADLS Gen2, Synapse/Fabric SQL, Power BI, Python
(standard library only for the local demo), SQL, GitHub Actions for
tests.

## Repo structure

```text
adf/            Data Factory pipeline definitions (JSON)
sql/            Warehouse DDL, silver cleaning, gold marts, quality checks
src/            Local Python version of the same ETL and KPIs
sample_data/    Synthetic sales, products, stores, inventory CSVs
tests/          Unit tests for cleaning, dedupe, KPIs, stock-out flag
docs/           Data model, runbook, learning notes
config.example.json   Example settings (no secrets)
```

## Run the local demo

```bash
python3 src/run_demo.py
python3 -m unittest discover tests
```

No installs needed; it uses only the Python standard library.

Sample output from the included data:

```text
Bronze sales rows:      18
Silver sales rows:      15
Rejected sales rows:    3
  rejected SL006: duplicate sale_id
  rejected SL016: value out of range
  rejected SL017: missing key field
...
Gold: inventory health (latest snapshot)
  S01  P003  on_hand=5  reorder_at=10  days_of_cover=2.2  <-- stock-out risk
  S02  P005  on_hand=3  reorder_at=4  days_of_cover=6.0  <-- stock-out risk
...
KPIs (what Power BI would show)
  Total revenue:        $597.61
  Orders:               15
  Units sold:           39
  Average order value:  $39.84
  Gross margin:         55.24%
  Sell-through:         25.32%
  Stock-out risk items: 2
```

The three rejected sales and one rejected inventory row are in the
sample data on purpose, so the cleaning step has something real to do.

## Deploying on Azure

Short version: create ADLS Gen2 containers (landing, bronze, silver,
gold), a Data Factory, and a Synapse or Fabric warehouse; create
linked services with managed identity; import the pipeline JSON;
run `sql/01_ddl.sql`; upload the sample files; trigger the ingest
pipelines, then the transform pipeline; run the quality checks;
connect Power BI to the gold tables. The full checklist is in
[docs/runbook.md](docs/runbook.md).

Honest status: the definitions and SQL are written and reviewed, and
the logic is tested locally, but I have not run this exact set live
in an Azure subscription yet. That is my next step, and I would
rather say so than pretend.

## Problems I faced

- My first stock-out rule only checked the reorder point. It missed
  items that were above the reorder point but selling so fast they
  would run out before the supplier lead time. Now the flag also
  checks days of cover against lead time.
- Margin math with discounts tripped me up: discount cuts revenue,
  not cost. Checking the KPI by hand on tiny numbers fixed it.
- Data Factory vocabulary (linked service vs dataset vs pipeline)
  blurred together until I wrote the JSON by hand.

## What I learned

Medallion layers make debugging calm: check bronze, then silver,
then gold. Inventory is a snapshot, not an event, and needs a
different fact table from sales. And a reject table with reasons is
worth more than a clean-looking load that silently dropped rows.
More detail in [docs/learning_notes.md](docs/learning_notes.md) and
[docs/data_model.md](docs/data_model.md).

## Next improvements

- Deploy live on Azure and fix what the portal flags
- Incremental loads and a proper date dimension
- Power BI report with DAX measures matching `src/kpis.py`
- Alerts on pipeline failure and rising stock-out risk
