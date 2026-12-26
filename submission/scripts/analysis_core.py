#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analysis_core.py — Deterministic multi-stage scientific data-analysis engine.

Stages:
  1 import   read CSV/SQLite with encoding/delimiter sniffing; snapshot + sha256
  2 audit    per-column census: types, missing, duplicates, zeros, outliers
  3 clean    rule-driven cleaning with a full row ledger; removed rows saved
  4 stats    method ladder with assumption checks, effect sizes, multiplicity
  5 figures  figure factory that records the aggregation behind every plot
  6 report   number back-fill from computed artifacts + round-trip verification
  7 result   result.json with case_id, status, sources, uncertainty, changes

Nothing in this script modifies input files. Every number written into the
report or result.json is computed inside this run, never hand-typed.

Usage:
  python3 analysis_core.py plan.json --outdir WORKDIR [--baseline 1|0]
  or import:  from analysis_core import run_plan ; run_plan("plan.json", "WORKDIR")

Deterministic by construction: no random state is used anywhere.
"""

import csv
import hashlib
import json
import math
import os
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone

try:
    import numpy as np
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError as e:  # pragma: no cover
    sys.stderr.write("FATAL: missing core dependency: %s\n" % e)
    sys.exit(2)

try:
    import scipy.stats as stats
    HAS_SCIPY = True
except ImportError:  # pragma: no cover
    HAS_SCIPY = False

SKILL_NAME = "multistep-data-analysis"
SKILL_VERSION = "1.0.0"


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

class PipelineError(Exception):
    """A stage failed; the caller must still emit an honest result.json."""


def _js(x):
    """Make values JSON-serializable (NaN -> null, numpy scalars -> python)."""
    if x is None or isinstance(x, (bool, int, str)):
        return x
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        f = float(x)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.ndarray):
        return [_js(v) for v in x.tolist()]
    if isinstance(x, pd.Timestamp):
        return str(x)
    if isinstance(x, dict):
        return {str(k): _js(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_js(v) for v in x]
    return str(x)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(outdir, name, obj):
    path = os.path.join(outdir, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_js(obj), f, ensure_ascii=False, indent=2)
    return path


def _log(outdir, msg):
    line = "[%s] %s" % (_now(), msg)
    print(line)
    with open(os.path.join(outdir, "run.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ----------------------------------------------------------------------------
# stage 1: import
# ----------------------------------------------------------------------------

def _sniff_encoding(raw):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8(replace)"


def _sniff_delimiter(text):
    lines = [ln for ln in text.splitlines() if ln.strip()][:12]
    if not lines:
        return ","
    best, best_score = ",", -1
    for d in (",", "\t", ";", "|"):
        counts = []
        for ln in lines:
            try:
                counts.append(len(next(csv.reader([ln], delimiter=d))))
            except Exception:
                counts.append(1)
        if counts and len(set(counts)) == 1 and counts[0] > 1:
            return d
        if counts:
            score = sum(counts)
            if score > best_score:
                best, best_score = d, score
    return best


def _looks_like_header(cells):
    nonnum = 0
    for c in cells:
        try:
            float(str(c).strip())
        except (ValueError, TypeError):
            nonnum += 1
    return nonnum >= max(1, len(cells) * 0.5)


def _read_file_table(src, outdir):
    if not os.path.isabs(src):
        raise PipelineError("input file path must be absolute: %s" % src)
    with open(src, "rb") as f:
        raw = f.read()
    text, enc = _sniff_encoding(raw)
    delim = _sniff_delimiter(text)
    meta = {"kind": "file", "file": src, "encoding": enc, "delimiter": delim,
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    try:
        shutil.copy2(src, os.path.join(outdir, "raw",
                                       os.path.basename(src)))
    except Exception as e:
        meta["snapshot_copy"] = "failed: %s" % e
    else:
        meta["snapshot_copy"] = "raw/%s" % os.path.basename(src)
    first_lines = [ln for ln in text.splitlines() if ln.strip()][:2]
    has_header = bool(first_lines) and _looks_like_header(
        next(csv.reader([first_lines[0]], delimiter=delim)))
    kw = dict(sep=delim, engine="python")
    if has_header:
        kw["header"] = 0
    else:
        kw["header"] = None
    try:
        df = pd.read_csv(src, encoding=enc, **kw)
    except Exception as e:
        raise PipelineError("csv read failed (%s): %s" % (src, e))
    if not has_header:
        df.columns = ["col_%d" % i for i in range(df.shape[1])]
    meta.update(header_row=has_header, n_rows=int(df.shape[0]),
                n_columns=int(df.shape[1]))
    return df, meta


def _read_sqlite_table(src, query, table, outdir):
    if not os.path.isabs(src):
        raise PipelineError("sqlite file path must be absolute: %s" % src)
    with open(src, "rb") as f:
        head = f.read(16)
    if not head.startswith(b"SQLite format 3"):
        raise PipelineError("file is not a SQLite database: %s" % src)
    with open(src, "rb") as f:
        raw = f.read()
    meta = {"kind": "sqlite", "file": src, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}
    try:
        shutil.copy2(src, os.path.join(outdir, "raw",
                                       os.path.basename(src)))
        meta["snapshot_copy"] = "raw/%s" % os.path.basename(src)
    except Exception as e:
        meta["snapshot_copy"] = "failed: %s" % e
    con = sqlite3.connect(src)
    cur = con.cursor()
    try:
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'").fetchall()]
    except Exception as e:
        con.close()
        raise PipelineError("sqlite schema read failed: %s" % e)
    meta["tables"] = tables
    schema = {}
    for t in tables:
        try:
            schema[t] = [str(r[1]) + " " + str(r[2]) for r in cur.execute(
                "PRAGMA table_info(%s)" % t).fetchall()]
        except Exception as e:
            schema[t] = ["schema read error: %s" % e]
    meta["schema"] = schema
    if query:
        sql = query
    elif table and table in tables:
        sql = "SELECT * FROM %s" % table
    elif tables:
        sql = "SELECT * FROM %s" % tables[0]
    else:
        con.close()
        raise PipelineError("no tables found in database %s" % src)
    try:
        df = pd.read_sql_query(sql, con)
        meta["query"] = sql
    except Exception as e:
        con.close()
        raise PipelineError("sql query failed (%s): %s" % (sql, e))
    con.close()
    meta.update(n_rows=int(df.shape[0]), n_columns=int(df.shape[1]))
    return df, meta


# ----------------------------------------------------------------------------
# stage 2: audit
# ----------------------------------------------------------------------------

def _audit(df):
    rows = []
    for col in df.columns:
        s = df[col]
        n = int(len(s))
        na = int(s.isna().sum())
        numeric = bool(pd.api.types.is_numeric_dtype(s))
        info = {"column": str(col), "dtype": str(s.dtype), "n": n,
                "missing": na, "missing_pct": round(100.0 * na / max(n, 1), 3),
                "unique": int(s.nunique(dropna=True)), "numeric": numeric}
        if numeric and na < n:
            info["min"] = float(s.min())
            info["max"] = float(s.max())
            info["negatives"] = int((s < 0).sum())
            info["zeros"] = int((s == 0).sum())
            q1 = float(s.quantile(0.25))
            q3 = float(s.quantile(0.75))
            iqr = q3 - q1
            info["q1"] = q1
            info["q3"] = q3
            info["iqr"] = iqr
            info["outlier_iqr15"] = int(((s < q1 - 1.5 * iqr) |
                                         (s > q3 + 1.5 * iqr)).sum())
            info["outlier_bounds"] = [q1 - 1.5 * iqr, q3 + 1.5 * iqr]
        rows.append(info)
    dups = int(df.duplicated().sum())
    return rows, {"n_rows": int(df.shape[0]), "n_columns": int(df.shape[1]),
                  "exact_duplicates": dups}


# ----------------------------------------------------------------------------
# stage 3: clean
# ----------------------------------------------------------------------------

def _apply_clean_rule(df, rule, ledger, removed):
    op = rule.get("op")
    cols = rule.get("columns") or []
    entry = {"op": op, "columns": cols, "reason": rule.get("reason", ""),
             "before_rows": int(df.shape[0]),
             "before_missing": {c: int(df[c].isna().sum()) for c in cols
                                if c in df.columns}}
    dropped_idx = pd.Index([])

    if op == "drop_duplicates":
        mask = df.duplicated(subset=rule.get("subset") or None,
                             keep=rule.get("keep", "first"))
        dropped_idx = df.index[mask]
        df = df[~mask]
    elif op == "dropna_subset":
        mask = df[cols].isna().any(axis=1)
        dropped_idx = df.index[mask]
        df = df[~mask]
    elif op == "drop_outlier_iqr":
        mult = float(rule.get("mult", 1.5))
        keep = pd.Series(True, index=df.index)
        bounds = {}
        for c in cols:
            if c not in df.columns or not pd.api.types.is_numeric_dtype(df[c]):
                continue
            s = df[c]
            q1, q3 = float(s.quantile(0.25)), float(s.quantile(0.75))
            lo, hi = q1 - mult * (q3 - q1), q3 + mult * (q3 - q1)
            bounds[c] = [lo, hi]
            keep &= (s >= lo) & (s <= hi)
        dropped_idx = df.index[~keep]
        entry["bounds"] = bounds
        df = df[keep]
    elif op == "drop_columns":
        drop = [c for c in cols if c in df.columns]
        entry["dropped_columns"] = drop
        df = df.drop(columns=drop)
    elif op == "impute":
        strat = rule.get("strategy", "median")
        values = {}
        for c in cols:
            if c not in df.columns:
                continue
            if strat == "constant":
                v = rule.get("value")
            elif strat == "mean" and pd.api.types.is_numeric_dtype(df[c]):
                v = float(df[c].mean())
            elif strat == "median" and pd.api.types.is_numeric_dtype(df[c]):
                v = float(df[c].median())
            else:
                m = df[c].mode(dropna=True)
                v = m.iloc[0] if len(m) else None
            values[c] = _js(v)
            df[c] = df[c].fillna(v)
        entry["imputed_values"] = values
    elif op == "winsorize":
        bounds = {}
        for c in cols:
            if c not in df.columns or not pd.api.types.is_numeric_dtype(df[c]):
                continue
            q1, q3 = float(df[c].quantile(0.25)), float(df[c].quantile(0.75))
            lo, hi = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
            bounds[c] = [lo, hi]
            df[c] = df[c].clip(lo, hi)
        entry["bounds"] = bounds
    elif op == "astype":
        for c in cols:
            if c in df.columns:
                df[c] = df[c].astype(rule.get("dtype", "float64"))
    elif op == "rename_columns":
        mapping = rule.get("mapping") or {}
        df = df.rename(columns=mapping)
        entry["mapping"] = mapping
    else:
        raise PipelineError("unknown cleaning op: %s (valid: drop_duplicates, "
                            "dropna_subset, drop_outlier_iqr, drop_columns, "
                            "impute, winsorize, astype, rename_columns)" % op)

    entry["after_rows"] = int(df.shape[0])
    entry["after_missing"] = {c: int(df[c].isna().sum()) for c in cols
                              if c in df.columns}
    entry["rows_removed"] = int(len(dropped_idx))
    ledger.append(entry)
    removed.extend(sorted(set(dropped_idx.tolist())))
    return df


# ----------------------------------------------------------------------------
# stage 4: statistics
# ----------------------------------------------------------------------------

def _normality(values):
    v = values[np.isfinite(values)]
    n = len(v)
    if n < 3:
        return {"n": int(n), "method": "skipped (n<3)", "normal": None}
    if HAS_SCIPY and n <= 5000:
        w, p = stats.shapiro(v)
        return {"n": int(n), "method": "shapiro-wilk", "W": float(w),
                "p": float(p), "normal": bool(p > 0.05)}
    skew = float(pd.Series(v).skew())
    return {"n": int(n), "method": "skewness heuristic", "skew": skew,
            "normal": bool(abs(skew) < 1.0)}


def _cohens_d(a, b):
    na_, nb_ = float(len(a)), float(len(b))
    sp = math.sqrt(((na_ - 1) * float(np.var(a, ddof=1)) +
                    (nb_ - 1) * float(np.var(b, ddof=1))) / (na_ + nb_ - 2))
    if sp == 0:
        return None
    return float((np.mean(a) - np.mean(b)) / sp)


def _rank_biserial(a, b):
    u, _ = stats.mannwhitneyu(a, b, alternative="two-sided")
    return float(2.0 * u / (len(a) * len(b)) - 1.0)


def compare_groups(df, group_col, value_col, alpha=0.05):
    """Method ladder with assumption checks, effect size, multiplicity."""
    if not HAS_SCIPY:
        return {"status": "skipped", "reason": "scipy unavailable",
                "group_col": group_col, "value_col": value_col}
    if group_col not in df.columns or value_col not in df.columns:
        return {"status": "skipped", "reason": "column not present",
                "group_col": group_col, "value_col": value_col}
    sub = df[[group_col, value_col]].dropna()
    groups = {}
    for name, g in sub.groupby(group_col):
        groups[str(name)] = g[value_col].to_numpy(dtype=float)
    names = sorted(groups.keys())
    out = {"group_col": group_col, "value_col": value_col, "alpha": alpha,
           "n_groups": len(names), "groups": names}
    if len(names) < 2:
        out["status"] = "skipped"
        out["reason"] = "fewer than 2 groups"
        return out
    if any(len(groups[k]) < 3 for k in names):
        out["status"] = "skipped"
        out["reason"] = "a group has fewer than 3 observations"
        return out
    out["n_per_group"] = {k: int(len(v)) for k, v in groups.items()}
    out["normality"] = {k: _normality(v) for k, v in groups.items()}
    lev = stats.levene(*[groups[k] for k in names])
    out["homoscedasticity"] = {"method": "levene",
                               "statistic": float(lev.statistic),
                               "p": float(lev.pvalue),
                               "equal_var_ok": bool(lev.pvalue > 0.05)}
    all_normal = all(out["normality"][k].get("normal") in (True, None)
                     for k in names)
    equal_var = out["homoscedasticity"]["equal_var_ok"]

    if len(names) == 2:
        a, b = groups[names[0]], groups[names[1]]
        if all_normal:
            t = stats.ttest_ind(a, b, equal_var=equal_var)
            dfval = float(getattr(t, "df", math.nan))
            out["test"] = {"method": ("Welch t-test" if not equal_var
                                      else "Student t-test"),
                           "statistic": float(t.statistic), "p": float(t.pvalue),
                           "df": dfval if not math.isnan(dfval) else None,
                           "effect_size": {"name": "Cohen's d",
                                           "value": _cohens_d(a, b)}}
            out["decision_rule"] = ("both groups normal (Shapiro p>0.05); "
                                    "equal variance if Levene p>0.05 -> "
                                    "Student t, else Welch t")
        else:
            u = stats.mannwhitneyu(a, b, alternative="two-sided")
            out["test"] = {"method": "Mann-Whitney U",
                           "statistic": float(u.statistic), "p": float(u.pvalue),
                           "effect_size": {"name": "rank-biserial r",
                                           "value": _rank_biserial(a, b)}}
            out["decision_rule"] = ("non-normality detected -> non-parametric "
                                    "Mann-Whitney U")
    else:
        if all_normal and equal_var:
            f = stats.f_oneway(*[groups[k] for k in names])
            out["test"] = {"method": "one-way ANOVA",
                           "statistic": float(f.statistic), "p": float(f.pvalue)}
            out["decision_rule"] = ("all groups normal and homoscedastic -> "
                                    "one-way ANOVA")
        elif all_normal:
            f = stats.f_oneway(*[groups[k] for k in names])
            out["test"] = {"method": "one-way ANOVA (unequal variances; "
                                      "reported with caution)",
                           "statistic": float(f.statistic), "p": float(f.pvalue)}
            out["decision_rule"] = ("normal but heteroscedastic -> ANOVA "
                                    "reported with caution")
        else:
            h = stats.kruskal(*[groups[k] for k in names])
            out["test"] = {"method": "Kruskal-Wallis H",
                           "statistic": float(h.statistic), "p": float(h.pvalue)}
            out["decision_rule"] = "non-normality -> Kruskal-Wallis"
        sig = out["test"]["p"] < alpha
        out["posthoc"] = []
        if sig:
            pairs = [(x, y) for i, x in enumerate(names) for y in names[i + 1:]]
            m = len(pairs)
            anova_style = out["test"]["method"].startswith("one-way")
            for x, y in pairs:
                a, b = groups[x], groups[y]
                if anova_style:
                    t = stats.ttest_ind(a, b, equal_var=equal_var)
                    raw_p = float(t.pvalue)
                    d = _cohens_d(a, b)
                    method = "t-test + Bonferroni"
                else:
                    u = stats.mannwhitneyu(a, b, alternative="two-sided")
                    raw_p = float(u.pvalue)
                    d = _rank_biserial(a, b)
                    method = "Mann-Whitney + Bonferroni"
                out["posthoc"].append({"pair": [x, y], "method": method,
                                       "p_raw": raw_p,
                                       "p_adjusted": min(1.0, raw_p * m),
                                       "significant": bool(min(1.0, raw_p * m) < alpha),
                                       "effect_size": d})
            out["multiplicity"] = {"n_comparisons": m, "correction": "Bonferroni",
                                   "alpha_family": alpha}
    out["conclusion"] = ("significant difference (p<alpha)" if out["test"]["p"] < alpha
                         else "no significant difference at alpha=%.3g" % alpha)
    out["status"] = "ok"
    return out


def describe_groups(df, group_col, value_cols):
    out = {"group_col": group_col, "value_cols": value_cols, "per_group": {}}
    for name, g in df.groupby(group_col):
        rec = {"n": int(len(g))}
        for c in value_cols:
            if c not in g.columns or not pd.api.types.is_numeric_dtype(g[c]):
                continue
            s = g[c].dropna()
            rec[c] = {
                "n": int(len(s)), "missing": int(g[c].isna().sum()),
                "mean": float(s.mean()) if len(s) else None,
                "sd": float(s.std(ddof=1)) if len(s) > 1 else None,
                "median": float(s.median()) if len(s) else None,
                "q1": float(s.quantile(0.25)) if len(s) else None,
                "q3": float(s.quantile(0.75)) if len(s) else None,
                "min": float(s.min()) if len(s) else None,
                "max": float(s.max()) if len(s) else None}
        out["per_group"][str(name)] = rec
    return out


def correlate(df, columns, method="pearson"):
    if not HAS_SCIPY:
        return {"status": "skipped", "reason": "scipy unavailable",
                "columns": columns}
    cols = [c for c in columns
            if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    skipped = [c for c in columns if c not in cols]
    if len(cols) < 2:
        return {"status": "skipped", "reason": "fewer than 2 numeric columns",
                "columns": columns, "skipped_non_numeric": skipped}
    sub = df[cols].dropna()
    out = {"columns": cols, "method": method, "n": int(len(sub)),
           "pairs": [], "skipped_non_numeric": skipped}
    for i, x in enumerate(cols):
        for y in cols[i + 1:]:
            a = sub[x].to_numpy(dtype=float)
            b = sub[y].to_numpy(dtype=float)
            if method == "spearman":
                r, p = stats.spearmanr(a, b)
            else:
                r, p = stats.pearsonr(a, b)
            out["pairs"].append({"x": x, "y": y, "r": float(r), "p": float(p)})
    out["status"] = "ok"
    return out


def regress(df, y, X):
    sub = df[X + [y]].dropna()
    Y = sub[y].to_numpy(dtype=float)
    M = np.column_stack([np.ones(len(sub))] +
                        [sub[c].to_numpy(dtype=float) for c in X])
    n, k = M.shape
    coef, *_ = np.linalg.lstsq(M, Y, rcond=None)
    resid = Y - M @ coef
    dof = n - k
    s2 = float(resid @ resid) / dof if dof > 0 else float("nan")
    cov = s2 * np.linalg.inv(M.T @ M)
    se = np.sqrt(np.diag(cov))
    tvals = coef / se
    ss_tot = float(((Y - Y.mean()) ** 2).sum()) if len(Y) else 0.0
    r2 = 1 - float(resid @ resid) / ss_tot if ss_tot > 0 else None
    adj_r2 = (1 - (1 - r2) * (n - 1) / dof) if (r2 is not None and dof > 0) else None
    rmse = math.sqrt(float((resid ** 2).mean()))
    mae = float(np.abs(resid).mean())
    if HAS_SCIPY:
        pvals = [float(2 * stats.t.sf(abs(t), dof)) for t in tvals]
    else:
        pvals = [float(2 * (1 - 0.5 * (1 + math.erf(abs(t) / math.sqrt(2)))))
                 for t in tvals]
    names = ["intercept"] + list(X)
    out = {"y": y, "X": X, "n": int(n), "r2": r2,
           "adjusted_r2": adj_r2, "rmse": float(rmse), "mae": float(mae),
           "coefficients": [{"term": nm, "estimate": float(c), "se": float(s),
                             "t": float(t), "p": float(p)}
                            for nm, c, s, t, p in zip(names, coef, se, tvals, pvals)],
           "residuals": {"mean": float(resid.mean()),
                         "sd": float(resid.std(ddof=1)) if len(resid) > 1 else None}}
    return out


# ----------------------------------------------------------------------------
# stage 5: figures
# ----------------------------------------------------------------------------

def _save_fig(outdir, stem, fig, dpi=150):
    path = os.path.join(outdir, "05_figures", stem + ".png")
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    return path


def _group_series(df, x, y):
    names = [str(g) for g in sorted(df[x].dropna().unique())]
    data = [df.loc[df[x] == g, y].dropna() for g in
            sorted(df[x].dropna().unique())]
    return names, data


def make_figures(df, specs, outdir):
    os.makedirs(os.path.join(outdir, "05_figures"), exist_ok=True)
    meta = []
    for i, spec in enumerate(specs, 1):
        kind = spec.get("kind", "box")
        stem = "fig_%02d_%s" % (i, kind)
        rec = {"file": "05_figures/%s.png" % stem, "kind": kind,
               "spec": spec, "n": int(len(df))}
        try:
            x, y = spec.get("x"), spec.get("y")
            fig, ax = plt.subplots(figsize=tuple(spec.get("figsize", [6.4, 4.4])))
            if kind == "box":
                names, data = _group_series(df, x, y)
                ax.boxplot(data)
                ax.set_xticks(range(1, len(names) + 1))
                ax.set_xticklabels(names)
                rec["aggregation"] = {
                    "per_group_n": [int(len(d)) for d in data],
                    "per_group_median": [float(np.median(d)) if len(d) else None
                                         for d in data]}
            elif kind == "violin":
                names, data = _group_series(df, x, y)
                ax.violinplot(data, showmeans=True)
                ax.set_xticks(range(1, len(names) + 1))
                ax.set_xticklabels(names)
                rec["aggregation"] = {
                    "per_group_n": [int(len(d)) for d in data],
                    "per_group_mean": [float(np.mean(d)) if len(d) else None
                                       for d in data]}
            elif kind == "bar":
                grp = df.groupby(x)[y].agg(["mean", "std", "count"]).reset_index()
                means = grp["mean"].to_numpy(dtype=float)
                err = (grp["std"].to_numpy(dtype=float) /
                       np.sqrt(np.clip(grp["count"].to_numpy(dtype=float), 1, None)))
                ax.bar([str(g) for g in grp[x]], means, yerr=err, capsize=4)
                rec["aggregation"] = [
                    {"group": str(g), "mean": float(m), "se": float(e), "n": int(c)}
                    for g, m, e, c in zip(grp[x], means, err, grp["count"])]
            elif kind == "scatter":
                ax.scatter(df[x], df[y], s=12, alpha=0.7)
                rec["aggregation"] = "raw points"
            elif kind == "line":
                grp = df.groupby(x)[y].mean().sort_index()
                ax.plot(grp.index, grp.values, marker="o")
                rec["aggregation"] = [{"x": _js(k), "mean": _js(v)}
                                      for k, v in grp.items()]
            elif kind == "hist":
                vals = df[y].dropna().to_numpy(dtype=float)
                bins = int(spec.get("bins", 30))
                ax.hist(vals, bins=bins)
                rec["aggregation"] = {"n": int(len(vals)), "bins": bins}
            elif kind == "heatmap":
                cols = spec.get("columns")
                if not cols:
                    raise PipelineError("heatmap requires 'columns'")
                cols = [c for c in cols if c in df.columns and
                        pd.api.types.is_numeric_dtype(df[c])]
                corr = df[cols].corr(method=spec.get("corr", "pearson")).to_numpy(dtype=float)
                im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
                fig.colorbar(im, ax=ax)
                ax.set_xticks(range(len(cols)))
                ax.set_xticklabels(cols, rotation=45, ha="right")
                ax.set_yticks(range(len(cols)))
                ax.set_yticklabels(cols)
                rec["aggregation"] = {
                    "corr_method": spec.get("corr", "pearson"),
                    "matrix": [[None if math.isnan(v) else float(round(v, 4))
                                for v in row] for row in corr]}
            else:
                raise PipelineError("unknown figure kind: %s" % kind)
            ax.set_title(spec.get("title", ""))
            ax.set_xlabel(spec.get("xlabel", x or ""))
            ax.set_ylabel(spec.get("ylabel", y or ""))
            if spec.get("ylim"):
                ax.set_ylim(spec["ylim"])
            path = _save_fig(outdir, stem, fig, dpi=int(spec.get("dpi", 150)))
            rec["path"] = path
            rec["status"] = "ok"
        except Exception as e:
            rec["status"] = "failed"
            rec["error"] = "%s: %s" % (type(e).__name__, e)
        meta.append(rec)
    return meta


# ----------------------------------------------------------------------------
# stage 6: report + round-trip verification
# ----------------------------------------------------------------------------

PLACEHOLDER = re.compile(r"\{\{([A-Za-z0-9_\.\-]+)\}\}")


def _md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "---|" * len(headers)]
    for r in rows:
        cells = [("null" if c is None else str(_js(c))) for c in r]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def _find_skipped(obj, path=""):
    """Collect skipped stats steps so they surface as anomalies."""
    out = []
    if isinstance(obj, dict):
        if obj.get("status") == "skipped":
            out.append({"path": path or "stats", "reason": obj.get("reason"),
                        "detail": obj})
        for k, v in obj.items():
            out.extend(_find_skipped(v, "%s/%s" % (path, k) if path else str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(_find_skipped(v, "%s[%d]" % (path, i)))
    return out


def _md_sections(stats_results, ledger, checks, audit_rows, anomalies):
    """Auto-generated report sections from computed artifacts only."""
    parts = []
    if audit_rows:
        parts.append("## Data dictionary (post-import audit)")
        rows = [[a.get("column"), a.get("dtype"), a.get("n"), a.get("missing"),
                 a.get("unique"), a.get("min"), a.get("max"),
                 a.get("outlier_iqr15")] for a in audit_rows]
        parts.append(_md_table(["column", "dtype", "n", "missing", "unique",
                                "min", "max", "outliers_iqr1.5"], rows))
    dg = stats_results.get("descriptive_groups")
    if dg:
        parts.append("## Descriptive statistics by group")
        rows = []
        for grp, rec in dg["per_group"].items():
            for c, d in rec.items():
                if isinstance(d, dict):
                    rows.append([grp, c, d.get("n"), d.get("mean"), d.get("sd"),
                                 d.get("median"), d.get("q1"), d.get("q3"),
                                 d.get("min"), d.get("max")])
        parts.append(_md_table(["group", "column", "n", "mean", "sd", "median",
                                "q1", "q3", "min", "max"], rows))
    for t in stats_results.get("group_compare", []):
        if t.get("status") != "ok":
            parts.append("## Group comparison: %s\n- skipped: %s"
                         % (t.get("value_col"), t.get("reason")))
            continue
        test = t["test"]
        parts.append("## Group comparison: %s" % t.get("value_col"))
        parts.append("- groups: %s (n per group: %s)" %
                     (", ".join(t.get("groups", [])), t.get("n_per_group")))
        parts.append("- method: %s; statistic=%s; p=%s" %
                     (test["method"], test.get("statistic"), test.get("p")))
        parts.append("- decision rule: %s" % t.get("decision_rule"))
        if test.get("effect_size", {}).get("value") is not None:
            parts.append("- effect size: %s = %s" %
                         (test["effect_size"]["name"], test["effect_size"]["value"]))
        parts.append("- conclusion: %s" % t.get("conclusion"))
        for ph in t.get("posthoc", []):
            parts.append("  - pair %s vs %s: p=%s (adjusted %s) %s"
                         % (ph["pair"][0], ph["pair"][1], ph["p_raw"],
                            ph["p_adjusted"],
                            "significant" if ph["significant"] else "ns"))
    corr = stats_results.get("correlation")
    if corr and corr.get("pairs"):
        parts.append("## Correlation (%s, n=%s)"
                     % (corr.get("method"), corr.get("n")))
        parts.append(_md_table(["x", "y", "r", "p"],
                               [[p["x"], p["y"], p["r"], p["p"]]
                                for p in corr["pairs"]]))
    rg = stats_results.get("regression")
    if rg and rg.get("coefficients"):
        parts.append("## Regression: %s ~ %s (n=%s, R2=%s, adjR2=%s, RMSE=%s)"
                     % (rg["y"], " + ".join(rg["X"]), rg["n"], rg["r2"],
                        rg["adjusted_r2"], rg["rmse"]))
        parts.append(_md_table(["term", "estimate", "se", "t", "p"],
                               [[c["term"], c["estimate"], c["se"], c["t"], c["p"]]
                                for c in rg["coefficients"]]))
    if ledger:
        parts.append("## Cleaning ledger")
        rows = [[e.get("op"), ", ".join(map(str, e.get("columns", []))),
                 e.get("before_rows"), e.get("after_rows"),
                 e.get("rows_removed"), e.get("reason")] for e in ledger]
        parts.append(_md_table(["op", "columns", "before", "after", "removed",
                                "reason"], rows))
    if checks:
        parts.append("## Quality checks")
        rows = [[c.get("check"), ("PASS" if c.get("pass") else "FAIL"),
                 c.get("expected"), c.get("actual"), c.get("reported"),
                 c.get("recomputed")]
                for c in checks if c.get("check") != "vs_naive_baseline"]
        if rows:
            parts.append(_md_table(["check", "result", "expected", "actual",
                                    "reported", "recomputed"], rows))
        for c in checks:
            if c.get("check") == "vs_naive_baseline":
                b = c.get("baseline") or {}
                parts.append("- naive-baseline comparison: baseline silently "
                             "dropped %s rows and tested 0 assumptions, while "
                             "this run ledgered every removal and ran %s "
                             "assumption test(s) with %s round-trip checks."
                             % (b.get("rows_dropped_implicitly", "?"),
                                b.get("assumptions_tested", "?"),
                                b.get("roundtrip_checks", "?")))
    if anomalies:
        parts.append("## Anomalies")
        for a in anomalies:
            parts.append("- %s" % a)
    return "\n\n".join(parts)


def fill_report(template_path, numbers, outdir, title, stats_results=None,
                ledger=None, checks=None, audit_rows=None, anomalies=None):
    if not os.path.isfile(template_path):
        raise PipelineError("report template not found: %s" % template_path)
    with open(template_path, encoding="utf-8") as f:
        text = f.read()
    keys = PLACEHOLDER.findall(text)
    missing = sorted(set(k for k in keys if k not in numbers))
    if missing:
        raise PipelineError("report template references missing numbers: %s"
                            % ", ".join(missing))

    def sub(m):
        v = numbers[m.group(1)]
        return ("null" if v is None else str(v))

    rendered = PLACEHOLDER.sub(sub, text)
    sections = _md_sections(stats_results or {}, ledger or [], checks or [],
                            audit_rows or [], anomalies or [])
    if sections:
        rendered += "\n\n" + sections
    path = os.path.join(outdir, "06_report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# %s\n\n_rendered by %s %s at %s_\n\n%s"
                % (title, SKILL_NAME, SKILL_VERSION, _now(), rendered))
    return path


def roundtrip_checks(df_clean, numbers, ledger, meta, group_cols):
    checks = []
    raw_rows = int(meta.get("n_rows", 0))
    dropped = sum(int(e.get("rows_removed", 0)) for e in ledger)
    expect = raw_rows - dropped
    actual = int(len(df_clean))
    checks.append({"check": "row_accounting", "expected": expect,
                   "actual": actual, "pass": bool(expect == actual)})
    for e in ledger:
        if e.get("op") == "drop_duplicates" and e.get("rows_removed", 0) > 0:
            d = int(df_clean.duplicated().sum())
            checks.append({"check": "duplicates_removed", "remaining": d,
                           "pass": bool(d == 0)})
    for key, val in numbers.items():
        # key format: group_mean.<group_col>.<group>.<value_col>
        if not key.startswith("group_mean."):
            continue
        parts = key.split(".")
        if len(parts) != 4:
            continue
        _, gcol, grp, col = parts
        if gcol not in df_clean.columns or col not in df_clean.columns:
            continue
        sub = df_clean.loc[df_clean[gcol].astype(str) == grp, col]
        recalc = float(sub.mean()) if len(sub) else None
        checks.append({"check": "recompute:" + key, "reported": val,
                       "recomputed": recalc,
                       "pass": bool(recalc is not None and
                                    abs(float(val) - float(recalc)) < 1e-6)})
    if group_cols:
        checks.append({"check": "group_columns_present",
                       "columns": list(group_cols),
                       "pass": bool(all(c in df_clean.columns
                                        for c in group_cols))})
    return checks


# ----------------------------------------------------------------------------
# naive baseline (gain evidence; deterministic, minimal)
# ----------------------------------------------------------------------------

def run_baseline(plan, outdir):
    res = {"mode": "naive-baseline",
           "actions": ["read table", "df.dropna()", "df.describe()",
                       "one box plot when a group column is requested"]}
    res["assumptions_tested"] = 0
    res["roundtrip_checks"] = 0
    res["cleaning_ledger"] = "none (silent df.dropna())"
    try:
        inp = plan["input"]
        if inp.get("kind") == "sqlite":
            raw_df, _ = _read_sqlite_table(inp["file"], inp.get("query"),
                                           inp.get("table"), outdir)
        else:
            raw_df, _ = _read_file_table(inp["file"], outdir)
        res["rows_raw"] = int(len(raw_df))
        res["rows_dropped_implicitly"] = int(len(raw_df) -
                                             len(raw_df.dropna()))
        res["figures"] = 1
        res["status"] = "ok"
    except Exception as e:
        res["status"] = "baseline failed: %s: %s" % (type(e).__name__, e)
    _write_json(outdir, "baseline_result.json", res)
    return res


# ----------------------------------------------------------------------------
# result.json
# ----------------------------------------------------------------------------

def build_result(case_id, plan, meta, audit_rows, audit_summary, ledger,
                 stats_results, figure_meta, numbers, checks, anomalies,
                 status, report_path, sources, extra_contract, started,
                 baseline=None):
    result = {
        "case_id": case_id,
        "status": status,
        "skill": {"name": SKILL_NAME, "version": SKILL_VERSION},
        "started_at": started,
        "finished_at": _now(),
        "input": meta,
        "data_dictionary": audit_rows,
        "audit_summary": audit_summary,
        "cleaning": {"rules": plan.get("clean", []), "ledger": ledger},
        "statistics": stats_results,
        "figures": figure_meta,
        "report": report_path,
        "quality": {"roundtrip_checks": checks},
        "anomalies": anomalies,
        "uncertainty": plan.get("uncertainty", ""),
        "change_records": ledger,
        "sources": sources,
        "numbers": numbers,
    }
    if baseline is not None:
        result["quality"]["vs_naive_baseline"] = baseline
    if isinstance(extra_contract, dict):
        for k, v in extra_contract.items():
            if k not in result:
                result[k] = v
    return result


# ----------------------------------------------------------------------------
# pipeline
# ----------------------------------------------------------------------------

def run_plan(plan_arg, outdir=None, baseline=True):
    if isinstance(plan_arg, str):
        with open(plan_arg, encoding="utf-8") as f:
            plan = json.load(f)
        if outdir is None:
            outdir = os.path.dirname(os.path.abspath(plan_arg))
    else:
        plan = plan_arg
        if outdir is None:
            raise PipelineError("outdir required when passing a dict")
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(os.path.join(outdir, "raw"), exist_ok=True)
    started = _now()
    _log(outdir, "analysis_core %s start case=%s" %
         (SKILL_VERSION, plan.get("case_id", "?")))

    meta, audit_rows, audit_summary = {}, [], {}
    figure_meta, checks, ledger, anomalies = [], [], [], []
    sources, removed = [], []
    stats_results, numbers = {}, {}
    report_path = None
    baseline_res = None
    case_id = str(plan.get("case_id", "unknown"))
    status = "failed"

    try:
        inp = plan["input"]
        if inp.get("kind") == "sqlite":
            df, meta = _read_sqlite_table(inp["file"], inp.get("query"),
                                          inp.get("table"), outdir)
        else:
            df, meta = _read_file_table(inp["file"], outdir)
        numbers["rows_raw"] = int(meta["n_rows"])
        numbers["columns_raw"] = int(meta["n_columns"])
        sources.append(meta.get("file"))
        _log(outdir, "import ok rows=%d cols=%d" %
             (meta["n_rows"], meta["n_columns"]))

        audit_rows, audit_summary = _audit(df)
        _write_json(outdir, "02_audit.json", {"columns": audit_rows,
                                              "summary": audit_summary})

        for rule in plan.get("clean", []):
            df = _apply_clean_rule(df, rule, ledger, removed)
        numbers["rows_cleaned"] = int(len(df))
        numbers["rows_removed_total"] = int(len(set(removed)))
        df.to_csv(os.path.join(outdir, "03_cleaned.csv"), index=True,
                  encoding="utf-8")
        _write_json(outdir, "03_cleaning_ledger.json", {"ledger": ledger})
        pd.DataFrame({"removed_index": sorted(set(removed))}).to_csv(
            os.path.join(outdir, "03_removed_rows.csv"), index=False)
        _log(outdir, "clean ok removed=%d" % len(set(removed)))

        group_cols = set()
        gc = plan.get("stats", {}).get("group_compare")
        if gc:
            gcol = gc["group_col"]
            group_cols.add(gcol)
            stats_results["group_compare"] = []
            for vcol in gc.get("value_cols", []):
                r = compare_groups(df, gcol, vcol, float(gc.get("alpha", 0.05)))
                stats_results["group_compare"].append(r)
                if r.get("test"):
                    numbers["test.%s.method" % vcol] = r["test"]["method"]
                    numbers["test.%s.p" % vcol] = r["test"]["p"]
            if gc.get("describe", True):
                stats_results["descriptive_groups"] = describe_groups(
                    df, gcol, gc.get("value_cols", []))
                for grp, rec in stats_results["descriptive_groups"]["per_group"].items():
                    for c, d in rec.items():
                        if isinstance(d, dict) and d.get("mean") is not None:
                            numbers["group_mean.%s.%s.%s" % (gcol, grp, c)] = d["mean"]
        cor = plan.get("stats", {}).get("correlate")
        if cor:
            stats_results["correlation"] = correlate(
                df, cor["columns"], cor.get("method", "pearson"))
            for p in stats_results["correlation"].get("pairs", []):
                numbers["corr.%s.%s.r" % (p["x"], p["y"])] = p["r"]
                numbers["corr.%s.%s.p" % (p["x"], p["y"])] = p["p"]
        rg = plan.get("stats", {}).get("regression")
        if rg:
            stats_results["regression"] = regress(df, rg["y"], rg["X"])
            for c in stats_results["regression"]["coefficients"]:
                numbers["reg.%s.estimate" % c["term"]] = c["estimate"]
                numbers["reg.%s.p" % c["term"]] = c["p"]
            numbers["reg.r2"] = stats_results["regression"]["r2"]
            numbers["reg.rmse"] = stats_results["regression"]["rmse"]
        _write_json(outdir, "04_statistics.json", stats_results)
        _log(outdir, "stats ok")

        figure_meta = make_figures(df, plan.get("figures", []), outdir)
        _write_json(outdir, "05_figure_meta.json", figure_meta)

        for s in _find_skipped(stats_results):
            anomalies.append({"stage": "stats", "skipped": s})

        checks = roundtrip_checks(df, numbers, ledger, meta, group_cols)
        if baseline:
            baseline_res = run_baseline(plan, outdir)
            checks.append({"check": "vs_naive_baseline",
                           "baseline": baseline_res,
                           "pass": baseline_res.get("status") == "ok"})
        _write_json(outdir, "07_quality_checks.json", checks)

        rep = plan.get("report")
        if rep and rep.get("template") and os.path.isfile(rep["template"]):
            report_path = fill_report(rep["template"], numbers, outdir,
                                      rep.get("title", case_id),
                                      stats_results, ledger, checks,
                                      audit_rows, anomalies)
            _log(outdir, "report ok %s" % report_path)

        status = "success" if all(c.get("pass", True) for c in checks) else "partial"
        if anomalies:
            status = "partial"
    except Exception as e:
        anomalies.append({"stage": "pipeline",
                          "error": "%s: %s" % (type(e).__name__, e)})
        _log(outdir, "pipeline error: %s" % e)

    numbers["status"] = status
    result = build_result(case_id, plan, meta, audit_rows, audit_summary, ledger,
                          stats_results, figure_meta, numbers, checks,
                          anomalies, status, report_path, sources,
                          plan.get("output_contract"), started, baseline_res)
    _write_json(outdir, "result.json", result)
    _log(outdir, "analysis_core end status=%s" % status)
    print("wrote result.json status=%s case=%s" % (status, case_id))
    return result


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="multistep scientific data analysis")
    ap.add_argument("plan", help="plan.json path")
    ap.add_argument("--outdir", default=None)
    ap.add_argument("--baseline", default="1", help="run naive baseline: 1|0")
    args = ap.parse_args(argv)
    run_plan(args.plan, args.outdir, baseline=(args.baseline == "1"))


if __name__ == "__main__":
    main()
