"""Generate a reproducible synthetic sales dataset (data/sales.csv)."""
from pathlib import Path
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)
months = pd.date_range("2024-01-01", periods=24, freq="MS")
regions = {"North": 1.00, "South": 0.85, "East": 1.20, "West": 0.95}
products = {"Laptop": 900.0, "Phone": 600.0, "Tablet": 350.0}
base_units = {"Laptop": 40, "Phone": 90, "Tablet": 55}

rows = []
for i, m in enumerate(months):
    trend = 1 + 0.015 * i
    season = 1.25 if m.month in (11, 12) else (0.9 if m.month in (2, 3) else 1.0)
    for r, rf in regions.items():
        for p, price in products.items():
            units = base_units[p] * rf * trend * season * rng.normal(1, 0.08)
            units = int(max(units, 1))
            unit_price = round(price * rng.normal(1, 0.03), 2)
            marketing = round(units * rng.uniform(8, 14) + rng.normal(0, 150), 2)
            rows.append([m.strftime("%Y-%m-%d"), r, p, units, unit_price,
                         round(units * unit_price, 2), marketing])

df = pd.DataFrame(rows, columns=["date", "region", "product", "units",
                                 "unit_price", "revenue", "marketing_spend"])
out = Path(__file__).with_name("sales.csv")
df.to_csv(out, index=False)
print(f"Wrote {out} with {len(df)} rows")
