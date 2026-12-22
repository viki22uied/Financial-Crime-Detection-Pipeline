"""Make sample CSV files with hidden money-laundering rings.

The people, payments and rings are all made up. Some honest customers also
pay money in a circle or quickly pass money on, and some fraud never closes
the circle, so the problem is not perfectly easy.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def payments(rng, prefix, people, days, normal, rings):
    accounts = np.array([f"{prefix}{i:05d}" for i in range(people)])
    shops = np.array([f"{prefix}SHOP{i:03d}" for i in range(people // 50)])
    popularity = rng.pareto(1.5, len(shops)) + 0.1
    usual = rng.lognormal(4.5, 0.9, people)
    friends = rng.integers(0, people, (people, 5))
    rows = []

    def day_hour(n):
        return rng.integers(0, days, n) * 24 + rng.normal(14, 4, n).clip(0, 23.9)

    who = rng.integers(0, people, normal)
    to_shop = rng.random(normal) < 0.6
    when, value = day_hour(normal), usual[who] * rng.lognormal(0, 0.7, normal)
    shop = rng.choice(shops, normal, p=popularity / popularity.sum())
    friend = friends[who, rng.integers(0, 5, normal)]
    for i in range(normal):
        if not to_shop[i] and friend[i] == who[i]:
            continue
        target = shop[i] if to_shop[i] else accounts[friend[i]]
        rows.append((when[i], "PAYMENT" if to_shop[i] else "TRANSFER", value[i], accounts[who[i]], target, 0))

    def chain(fraud, closes):
        size = rng.integers(3, 6)
        members = rng.choice(accounts, size + 1, replace=False)
        order = list(members[:size]) + [members[0] if closes else members[size]]
        t, value = float(day_hour(1)[0]), float(rng.lognormal(8.0 if fraud else 6.5, 0.9))
        for a, b in zip(order, order[1:]):
            rows.append((t, "TRANSFER", value, a, b, int(fraud)))
            t += rng.exponential(8 if fraud else 14) + 0.2
            value *= rng.uniform(0.88, 0.99) if fraud else rng.uniform(0.75, 1.0)

    for _ in range(rings):
        chain(True, rng.random() < 0.75)
    for _ in range(rings // 2):  # honest groups, for example friends sharing costs
        chain(False, rng.random() < 0.5)

    df = pd.DataFrame(rows, columns=["step", "type", "amount", "nameOrig", "nameDest", "isFraud"])
    df = df[df["step"] < days * 24].sort_values("step")
    return df.round({"step": 2, "amount": 2})


def main(folder="data/raw", scale=1.0, seed=7):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    for name, prefix, people, normal, rings in (
            ("online_payments", "C", 2000, 24000, 160), ("mobile_money", "M", 1200, 12000, 80)):
        df = payments(rng, prefix, people, 90, int(normal * scale), int(rings * scale))
        df.to_csv(folder / f"{name}.csv", index=False)
        print(f"{name}.csv: {len(df)} rows, {df['isFraud'].sum()} fraud")
    n = int(500 * scale)
    pd.DataFrame({"date": pd.Timestamp("2024-01-01") + pd.to_timedelta(rng.integers(0, 90, n), "D"),
                  "state": rng.choice(["CA", "TX", "NY", "FL"], n),
                  "amount": rng.lognormal(12, 0.6, n).round(2),
                  "entity": [f"Company {i}" for i in rng.integers(0, 80, n)]}
                 ).to_csv(folder / "fincen_mortgage.csv", index=False)
    pd.DataFrame({"ID": range(1, n + 1), "LIMIT_BAL": rng.integers(1, 80, n) * 10000,
                  "SEX": rng.integers(1, 3, n), "EDUCATION": rng.integers(1, 5, n),
                  "default.payment": (rng.random(n) < 0.2).astype(int)}
                 ).to_csv(folder / "credit_card.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", default="data/raw")
    parser.add_argument("--scale", type=float, default=1.0)
    args = parser.parse_args()
    main(args.folder, args.scale)
