"""Generate local synthetic test fixtures (self-test only, NOT submitted).

Mirrors the three fixed-case dataset families named in the challenge statement
(Concrete 1030 / Iris 150 / Wine 178 + SQLite) with deliberately injected
defects: duplicates, missing values, IQR outliers, mixed types, DB anomalies.
Deterministic (fixed seed); sizes match the challenge's stated row counts.
"""
import os
import sqlite3

import numpy as np
import pandas as pd

OUT = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(42)


def inject_duplicates(df, n, out):
    dup = df.sample(n, random_state=7).copy()
    pd.concat([df, dup], ignore_index=True).to_csv(out, index=False)


def make_iris():
    n = 50
    spec = ["setosa"] * n + ["versicolor"] * n + ["virginica"] * n
    mu = {"setosa": (5.0, 3.4, 1.5, 0.25),
          "versicolor": (5.9, 2.8, 4.3, 1.3),
          "virginica": (6.6, 3.0, 5.5, 2.0)}
    sd = 0.25
    rows = []
    for s in spec:
        rows.append([s] + [float(rng.normal(m, sd)) for m in mu[s]])
    df = pd.DataFrame(rows, columns=["species", "sepal_length", "sepal_width",
                                     "petal_length", "petal_width"])
    # defects: 5 missing sepal_length, 2 outliers in petal_length, 3 duplicate rows
    miss_idx = rng.choice(df.index, 5, replace=False)
    df.loc[miss_idx, "sepal_length"] = np.nan
    df.loc[rng.choice(df.index, 2, replace=False), "petal_length"] = 9.9
    inject_duplicates(df, 3, os.path.join(OUT, "iris_like.csv"))
    print("iris_like.csv rows:", len(df) + 3)


def make_concrete():
    n = 1030
    cement = rng.uniform(100, 500, n)
    age = rng.integers(1, 100, n).astype(float)
    strength = 20 + 0.05 * cement + 0.12 * age + rng.normal(0, 5, n)
    df = pd.DataFrame({
        "cement": cement, "slag": rng.uniform(0, 200, n),
        "ash": rng.uniform(0, 200, n), "water": rng.uniform(120, 250, n),
        "superplasticizer": rng.uniform(0, 30, n),
        "coarse": rng.uniform(600, 1200, n), "fine": rng.uniform(500, 1000, n),
        "age": age, "strength": strength})
    # defects: 8 missing superplasticizer, 3 strength outliers, 4 duplicates
    df.loc[rng.choice(df.index, 8, replace=False), "superplasticizer"] = np.nan
    df.loc[rng.choice(df.index, 3, replace=False), "strength"] = 120.0
    inject_duplicates(df, 4, os.path.join(OUT, "concrete_like.csv"))
    print("concrete_like.csv rows:", len(df) + 4)


def make_wine_db():
    n = 178
    cultivar = np.repeat([1, 2, 3], [59, 71, 48])
    df = pd.DataFrame({
        "id": np.arange(1, n + 1),
        "cultivar": cultivar,
        "alcohol": np.where(cultivar == 1, rng.normal(13.7, 0.5, n),
                            np.where(cultivar == 2, rng.normal(12.3, 0.4, n),
                                     rng.normal(13.1, 0.4, n))),
        "malic_acid": rng.uniform(1, 5, n),
        "ash": rng.uniform(2, 3, n),
        "proline": rng.integers(200, 1600, n).astype(float)})
    # defects: 1 missing alcohol, 1 duplicate row, a stray negative proline
    df.loc[rng.choice(df.index, 1, replace=False), "alcohol"] = np.nan
    df.loc[rng.choice(df.index, 1, replace=False), "proline"] = -5.0
    dup = df.sample(1, random_state=3)
    df = pd.concat([df, dup], ignore_index=True)
    batches = pd.DataFrame({"batch_id": [1, 2, 3],
                            "cultivar": [1, 2, 3],
                            "harvest_year": [1991, 1992, 1993]})
    path = os.path.join(OUT, "wine_like.db")
    if os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    df.to_sql("observations", con, index=False)
    batches.to_sql("batches", con, index=False)
    con.close()
    print("wine_like.db rows:", len(df))


if __name__ == "__main__":
    make_iris()
    make_concrete()
    make_wine_db()
