"""Run the local demo: python3 src/run_demo.py

No Azure account needed. This runs the same bronze -> silver -> gold
steps the Data Factory pipelines describe, on the synthetic CSV files
in sample_data/.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from etl import run_pipeline
from kpis import summarise

DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def main():
    result = run_pipeline(DATA_DIR)
    kpis = summarise(result)

    print("Sales and Inventory Analytics on Azure - local demo")
    print("=" * 55)
    print(f"Bronze sales rows:      {len(result['bronze_sales'])}")
    print(f"Silver sales rows:      {len(result['silver_sales'])}")
    print(f"Rejected sales rows:    {len(result['rejected_sales'])}")
    for row in result["rejected_sales"]:
        print(f"  rejected {row.get('sale_id', '?')}: {row['reject_reason']}")
    print(f"Bronze inventory rows:  {len(result['bronze_inventory'])}")
    print(f"Silver inventory rows:  {len(result['silver_inventory'])}")
    print()
    print("Gold: daily sales by store")
    for row in result["gold_daily_sales"]:
        print(
            f"  {row['sale_date']}  {row['store_id']}  "
            f"orders={row['orders']}  units={row['units']}  "
            f"revenue=${row['revenue']:.2f}"
        )
    print()
    print("Gold: inventory health (latest snapshot)")
    for row in result["gold_inventory"]:
        flag = "  <-- stock-out risk" if row["stockout_risk"] else ""
        cover = row["days_of_cover"] if row["days_of_cover"] is not None else "n/a"
        print(
            f"  {row['store_id']}  {row['product_id']}  on_hand={row['on_hand']}  "
            f"reorder_at={row['reorder_point']}  days_of_cover={cover}{flag}"
        )
    print()
    print("KPIs (what Power BI would show)")
    print(f"  Total revenue:        ${kpis['total_revenue']:.2f}")
    print(f"  Orders:               {kpis['orders']}")
    print(f"  Units sold:           {kpis['units_sold']}")
    print(f"  Average order value:  ${kpis['average_order_value']:.2f}")
    print(f"  Gross margin:         {kpis['gross_margin_pct']}%")
    print(f"  Sell-through:         {kpis['sell_through_pct']}%")
    print(f"  Stock-out risk items: {kpis['stockout_risk_items']}")


if __name__ == "__main__":
    main()
