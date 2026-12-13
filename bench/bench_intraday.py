"""Offline workload for the intraday backtest path.

Synthetic 5-minute bars -> lab.features.build -> lab.strategies -> lab.engine.run_symbol, the same code the
real backtest runs after the data is on disk. No network, deterministic, prints a stable digest.
"""
import hashlib
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import engine as E          # noqa: E402
from lab import features as F        # noqa: E402

SYMS = int(sys.argv[1]) if len(sys.argv) > 1 else 12
DAYS = 45
BARS = 75                            # 09:15 .. 15:25 in 5-minute steps
IST = "Asia/Kolkata"


CACHE = Path(__file__).resolve().parent.parent / ".bench_cache"


def synth(seed):
    """Bars come from a cache: generating them is harness cost, not project cost."""
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"syn{seed}.pkl"
    if p.exists():
        return pd.read_pickle(p)
    rng = np.random.default_rng(1000 + seed)
    days = [d for d in pd.date_range("2025-01-01", periods=DAYS * 2, freq="D") if d.weekday() < 5][:DAYS]
    n = len(days) * BARS
    r = rng.normal(0, 0.0012, n)
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.0004, n))
    wick = np.abs(rng.normal(0, 0.0016, n)) * c
    h = np.maximum(o, c) + wick
    l = np.minimum(o, c) - wick
    v = rng.integers(1000, 60000, n).astype(float)
    idx = pd.DatetimeIndex([d + pd.Timedelta(minutes=555 + 5 * k) for d in days for k in range(BARS)], tz=IST)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
    daily = df.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    pd.to_pickle((df, daily), p)
    return df, daily


def digest(rows):
    h = hashlib.sha256()
    for r in sorted((r["sym"], r["strat"], r["trend"], r["side"], r["ts"]) for r in rows):
        h.update(repr(r).encode())
    for r in sorted(rows, key=lambda r: (r["sym"], r["strat"], r["trend"], r["side"], r["ts"])):
        h.update(repr([round(float(r[m]), 6) for m in E.MODES]).encode())
    return h.hexdigest()[:16]


def main():
    t0 = time.time()
    idx_df, idx_daily = synth(999)
    ix0 = F.build(idx_df, idx_daily, 5, None, 1)
    ix1 = F.build(F.mirror(idx_df), F.mirror(idx_daily), 5, None, -1)
    ctx = (F.index_context(ix0), F.index_context(ix1))
    rows = []
    for s in range(SYMS):
        df, daily = synth(s)
        f = F.build(df, daily, 5, ctx[0], 1)
        fm = F.build(F.mirror(df), F.mirror(daily), 5, ctx[1], -1)
        rows += E.run_symbol(f"SYN{s:02d}", f, fm, E.cost_frac(f"SYN{s:02d}"), ("D", "I", "DI"))
    print(len(rows), "trades", digest(rows), "symbols", SYMS)


if __name__ == "__main__":
    main()
