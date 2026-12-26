"""KPI calculations for the gold layer.

These are the numbers a Power BI report would show. I kept the formulas
in plain Python first so I could check them by hand on the sample data
before writing the same logic in SQL and DAX.
"""


def total_revenue(clean_sales_rows):
    return round(sum(row["revenue"] for row in clean_sales_rows), 2)


def average_order_value(clean_sales_rows):
    if not clean_sales_rows:
        return 0.0
    return round(total_revenue(clean_sales_rows) / len(clean_sales_rows), 2)


def gross_margin_pct(clean_sales_rows, products):
    """Revenue minus product cost, as a percentage of revenue.

    Discounts reduce revenue but not cost, which is exactly why margin
    drops on promotion days -- seeing that in the numbers taught me more
    than reading the definition.
    """
    revenue = total_revenue(clean_sales_rows)
    if revenue == 0:
        return 0.0
    cost = 0.0
    for row in clean_sales_rows:
        product = products.get(row["product_id"])
        if product:
            cost += row["quantity"] * float(product["cost_price"])
    return round((revenue - cost) / revenue * 100, 2)


def units_sold(clean_sales_rows):
    return sum(row["quantity"] for row in clean_sales_rows)


def stockout_risk_count(inventory_mart_rows):
    return sum(1 for row in inventory_mart_rows if row["stockout_risk"])


def sell_through_pct(clean_sales_rows, inventory_mart_rows):
    """Units sold divided by units sold plus units still on hand.

    A rough learning version of sell-through; a real one would use the
    starting inventory for the period.
    """
    sold = units_sold(clean_sales_rows)
    on_hand = sum(row["on_hand"] for row in inventory_mart_rows)
    if sold + on_hand == 0:
        return 0.0
    return round(sold / (sold + on_hand) * 100, 2)


def summarise(result):
    """Build the headline KPI dict from a pipeline result."""
    sales = result["silver_sales"]
    inventory = result["gold_inventory"]
    return {
        "total_revenue": total_revenue(sales),
        "orders": len(sales),
        "units_sold": units_sold(sales),
        "average_order_value": average_order_value(sales),
        "gross_margin_pct": gross_margin_pct(sales, result["products"]),
        "sell_through_pct": sell_through_pct(sales, inventory),
        "stockout_risk_items": stockout_risk_count(inventory),
        "rejected_sales_rows": len(result["rejected_sales"]),
        "rejected_inventory_rows": len(result["rejected_inventory"]),
    }
