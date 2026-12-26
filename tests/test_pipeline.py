"""Unit tests. Run from the repo root: python3 -m unittest discover tests"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from etl import (
    average_daily_units,
    clean_inventory,
    clean_sales,
    daily_sales_mart,
    inventory_health_mart,
    run_pipeline,
)
from kpis import average_order_value, gross_margin_pct, sell_through_pct, summarise

DATA_DIR = Path(__file__).resolve().parent.parent / "sample_data"


def sale(sale_id="SL1", quantity="2", price="10.00", discount="0", **extra):
    row = {
        "sale_id": sale_id,
        "sale_date": "2026-12-20",
        "store_id": "S01",
        "product_id": "P001",
        "quantity": quantity,
        "unit_price": price,
        "discount_pct": discount,
    }
    row.update(extra)
    return row


class TestCleanSales(unittest.TestCase):
    def test_revenue_applies_discount(self):
        clean, rejected = clean_sales([sale(quantity="2", price="10.00", discount="10")])
        self.assertEqual(rejected, [])
        self.assertEqual(clean[0]["revenue"], 18.0)

    def test_duplicate_sale_id_rejected(self):
        clean, rejected = clean_sales([sale(), sale()])
        self.assertEqual(len(clean), 1)
        self.assertEqual(rejected[0]["reject_reason"], "duplicate sale_id")

    def test_negative_quantity_rejected(self):
        clean, rejected = clean_sales([sale(quantity="-1")])
        self.assertEqual(clean, [])
        self.assertEqual(rejected[0]["reject_reason"], "value out of range")

    def test_missing_product_rejected(self):
        clean, rejected = clean_sales([sale(product_id="")])
        self.assertEqual(clean, [])
        self.assertEqual(rejected[0]["reject_reason"], "missing key field")

    def test_whitespace_is_trimmed(self):
        clean, _ = clean_sales([sale(sale_id=" SL9 ", store_id=" S01 ")])
        self.assertEqual(clean[0]["sale_id"], "SL9")
        self.assertEqual(clean[0]["store_id"], "S01")


class TestCleanInventory(unittest.TestCase):
    def test_negative_on_hand_rejected(self):
        rows = [{
            "snapshot_date": "2026-12-23", "store_id": "S01",
            "product_id": "P001", "on_hand": "-2",
            "reorder_point": "5", "lead_time_days": "5",
        }]
        clean, rejected = clean_inventory(rows)
        self.assertEqual(clean, [])
        self.assertEqual(len(rejected), 1)


class TestGoldMarts(unittest.TestCase):
    def test_daily_sales_groups_by_day_and_store(self):
        clean, _ = clean_sales([sale("SL1"), sale("SL2"), sale("SL3", store_id="S02")])
        mart = daily_sales_mart(clean)
        self.assertEqual(len(mart), 2)
        s01 = [r for r in mart if r["store_id"] == "S01"][0]
        self.assertEqual(s01["orders"], 2)
        self.assertEqual(s01["units"], 4)
        self.assertEqual(s01["revenue"], 40.0)

    def test_stockout_flag_at_reorder_point(self):
        inventory = [{
            "snapshot_date": "2026-12-23", "store_id": "S01",
            "product_id": "P001", "on_hand": 5,
            "reorder_point": 10, "lead_time_days": 3,
        }]
        mart = inventory_health_mart(inventory, {("S01", "P001"): 1.0})
        self.assertTrue(mart[0]["stockout_risk"])

    def test_stockout_flag_when_cover_shorter_than_lead_time(self):
        # 12 on hand is above reorder point 10, but at 4/day it lasts
        # 3 days and the supplier needs 7 -- still a risk.
        inventory = [{
            "snapshot_date": "2026-12-23", "store_id": "S01",
            "product_id": "P001", "on_hand": 12,
            "reorder_point": 10, "lead_time_days": 7,
        }]
        mart = inventory_health_mart(inventory, {("S01", "P001"): 4.0})
        self.assertEqual(mart[0]["days_of_cover"], 3.0)
        self.assertTrue(mart[0]["stockout_risk"])

    def test_healthy_stock_not_flagged(self):
        inventory = [{
            "snapshot_date": "2026-12-23", "store_id": "S01",
            "product_id": "P001", "on_hand": 40,
            "reorder_point": 10, "lead_time_days": 3,
        }]
        mart = inventory_health_mart(inventory, {("S01", "P001"): 2.0})
        self.assertFalse(mart[0]["stockout_risk"])

    def test_latest_snapshot_wins(self):
        inventory = [
            {"snapshot_date": "2026-12-22", "store_id": "S01",
             "product_id": "P001", "on_hand": 20,
             "reorder_point": 8, "lead_time_days": 4},
            {"snapshot_date": "2026-12-23", "store_id": "S01",
             "product_id": "P001", "on_hand": 18,
             "reorder_point": 8, "lead_time_days": 4},
        ]
        mart = inventory_health_mart(inventory, {})
        self.assertEqual(len(mart), 1)
        self.assertEqual(mart[0]["on_hand"], 18)
        self.assertIsNone(mart[0]["days_of_cover"])


class TestKpis(unittest.TestCase):
    def test_average_order_value(self):
        clean, _ = clean_sales([sale("SL1"), sale("SL2", quantity="1")])
        # revenues 20 and 10 -> average 15
        self.assertEqual(average_order_value(clean), 15.0)

    def test_gross_margin(self):
        clean, _ = clean_sales([sale(quantity="2", price="10.00")])
        products = {"P001": {"cost_price": "6.00"}}
        # revenue 20, cost 12 -> 40% margin
        self.assertEqual(gross_margin_pct(clean, products), 40.0)

    def test_sell_through(self):
        clean, _ = clean_sales([sale(quantity="3")])
        inventory = [{"on_hand": 7, "stockout_risk": False}]
        self.assertEqual(sell_through_pct(clean, inventory), 30.0)

    def test_empty_inputs_do_not_crash(self):
        self.assertEqual(average_order_value([]), 0.0)
        self.assertEqual(gross_margin_pct([], {}), 0.0)
        self.assertEqual(sell_through_pct([], []), 0.0)


class TestSampleDataEndToEnd(unittest.TestCase):
    def test_sample_pipeline_counts(self):
        result = run_pipeline(DATA_DIR)
        self.assertEqual(len(result["bronze_sales"]), 18)
        self.assertEqual(len(result["silver_sales"]), 15)
        self.assertEqual(len(result["rejected_sales"]), 3)
        self.assertEqual(len(result["rejected_inventory"]), 1)

    def test_sample_kpis_are_sane(self):
        kpis = summarise(run_pipeline(DATA_DIR))
        self.assertGreater(kpis["total_revenue"], 0)
        self.assertEqual(kpis["orders"], 15)
        self.assertGreaterEqual(kpis["stockout_risk_items"], 1)


if __name__ == "__main__":
    unittest.main()
