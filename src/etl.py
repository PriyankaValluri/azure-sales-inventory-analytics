"""Local bronze -> silver -> gold ETL simulation.

On Azure this flow runs in Azure Data Factory, ADLS Gen2 and
Synapse/Fabric. This module mirrors the same steps on CSV files so the
logic can be run and tested on a laptop without an Azure account.
Only the Python standard library is used.
"""

import csv
from collections import defaultdict
from pathlib import Path


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def clean_sales(rows):
    """Silver step for sales: trim, type, dedupe, drop impossible rows.

    Returns (clean_rows, rejected_rows). Rejected rows keep a reason so
    nothing disappears silently -- that was a lesson from my earlier
    customer integration project.
    """
    clean, rejected, seen_ids = [], [], set()
    for raw in rows:
        row = {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
        sale_id = row.get("sale_id", "")
        if not sale_id or not row.get("product_id") or not row.get("store_id"):
            rejected.append({**row, "reject_reason": "missing key field"})
            continue
        if sale_id in seen_ids:
            rejected.append({**row, "reject_reason": "duplicate sale_id"})
            continue
        try:
            quantity = int(row["quantity"])
            unit_price = float(row["unit_price"])
            discount_pct = float(row.get("discount_pct") or 0)
        except (KeyError, TypeError, ValueError):
            rejected.append({**row, "reject_reason": "bad numeric value"})
            continue
        if quantity <= 0 or unit_price < 0 or not 0 <= discount_pct <= 100:
            rejected.append({**row, "reject_reason": "value out of range"})
            continue
        seen_ids.add(sale_id)
        revenue = round(quantity * unit_price * (1 - discount_pct / 100), 2)
        clean.append({
            "sale_id": sale_id,
            "sale_date": row["sale_date"],
            "store_id": row["store_id"],
            "product_id": row["product_id"],
            "quantity": quantity,
            "unit_price": unit_price,
            "discount_pct": discount_pct,
            "revenue": revenue,
        })
    return clean, rejected


def clean_inventory(rows):
    """Silver step for inventory snapshots."""
    clean, rejected = [], []
    for raw in rows:
        row = {k: (v.strip() if isinstance(v, str) else v) for k, v in raw.items()}
        try:
            on_hand = int(row["on_hand"])
            reorder_point = int(row["reorder_point"])
            lead_time_days = int(row["lead_time_days"])
        except (KeyError, TypeError, ValueError):
            rejected.append({**row, "reject_reason": "bad numeric value"})
            continue
        if on_hand < 0 or reorder_point < 0 or lead_time_days <= 0:
            rejected.append({**row, "reject_reason": "value out of range"})
            continue
        clean.append({
            "snapshot_date": row["snapshot_date"],
            "store_id": row["store_id"],
            "product_id": row["product_id"],
            "on_hand": on_hand,
            "reorder_point": reorder_point,
            "lead_time_days": lead_time_days,
        })
    return clean, rejected


def daily_sales_mart(clean_sales_rows):
    """Gold mart: one row per day and store."""
    grouped = defaultdict(lambda: {"orders": 0, "units": 0, "revenue": 0.0})
    for row in clean_sales_rows:
        bucket = grouped[(row["sale_date"], row["store_id"])]
        bucket["orders"] += 1
        bucket["units"] += row["quantity"]
        bucket["revenue"] += row["revenue"]
    mart = []
    for (sale_date, store_id), values in sorted(grouped.items()):
        mart.append({
            "sale_date": sale_date,
            "store_id": store_id,
            "orders": values["orders"],
            "units": values["units"],
            "revenue": round(values["revenue"], 2),
        })
    return mart


def average_daily_units(clean_sales_rows):
    """Average units sold per day for each store/product pair."""
    totals = defaultdict(int)
    dates = set()
    for row in clean_sales_rows:
        totals[(row["store_id"], row["product_id"])] += row["quantity"]
        dates.add(row["sale_date"])
    day_count = max(len(dates), 1)
    return {key: units / day_count for key, units in totals.items()}


def inventory_health_mart(clean_inventory_rows, avg_daily):
    """Gold mart: latest snapshot per store/product with stock-out risk.

    Risk rule I settled on while learning: flag it if stock is at or
    below the reorder point, or if days of cover left is shorter than
    the supplier lead time. Either one alone missed cases in my sample.
    """
    latest = {}
    for row in clean_inventory_rows:
        key = (row["store_id"], row["product_id"])
        if key not in latest or row["snapshot_date"] > latest[key]["snapshot_date"]:
            latest[key] = row
    mart = []
    for (store_id, product_id), row in sorted(latest.items()):
        daily = avg_daily.get((store_id, product_id), 0.0)
        days_of_cover = round(row["on_hand"] / daily, 1) if daily > 0 else None
        at_reorder = row["on_hand"] <= row["reorder_point"]
        cover_too_short = days_of_cover is not None and days_of_cover < row["lead_time_days"]
        mart.append({
            "snapshot_date": row["snapshot_date"],
            "store_id": store_id,
            "product_id": product_id,
            "on_hand": row["on_hand"],
            "reorder_point": row["reorder_point"],
            "lead_time_days": row["lead_time_days"],
            "avg_daily_units": round(daily, 2),
            "days_of_cover": days_of_cover,
            "stockout_risk": bool(at_reorder or cover_too_short),
        })
    return mart


def run_pipeline(data_dir):
    """Run the full local flow and return every layer's result."""
    data_dir = Path(data_dir)
    bronze_sales = read_csv(data_dir / "sales.csv")
    bronze_inventory = read_csv(data_dir / "inventory.csv")
    products = {r["product_id"]: r for r in read_csv(data_dir / "products.csv")}
    stores = {r["store_id"]: r for r in read_csv(data_dir / "stores.csv")}

    silver_sales, rejected_sales = clean_sales(bronze_sales)
    silver_inventory, rejected_inventory = clean_inventory(bronze_inventory)

    gold_daily_sales = daily_sales_mart(silver_sales)
    gold_inventory = inventory_health_mart(
        silver_inventory, average_daily_units(silver_sales)
    )
    return {
        "bronze_sales": bronze_sales,
        "bronze_inventory": bronze_inventory,
        "products": products,
        "stores": stores,
        "silver_sales": silver_sales,
        "rejected_sales": rejected_sales,
        "silver_inventory": silver_inventory,
        "rejected_inventory": rejected_inventory,
        "gold_daily_sales": gold_daily_sales,
        "gold_inventory": gold_inventory,
    }
