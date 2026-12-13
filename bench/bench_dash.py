"""Offline workload for the dashboard's per-request work (what run.sh serves).

Synthetic 5-minute bars -> the smart-money read of a chart (sm/ and sx/ engines), the strategy trades drawn on a
chart (lab.live.chart_trades) and the swing read of a daily chart (lab.swing_live.trades_for). No network,
deterministic, prints a stable digest.
"""
import hashlib
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import live as LV            # noqa: E402
from lab import swing as S            # noqa: E402
from lab import swing_live as SW      # noqa: E402
from sm import smc as SM_SMC          # noqa: E402
from sx import smc as SX_SMC          # noqa: E402

SYMS = int(sys.argv[1]) if len(sys.argv) > 1 else 8
DAYS, BARS = 12, 75                   # 09:15 .. 15:25 in 5-minute steps
DDAYS = 1300                          # daily history for the swing read
IST = "Asia/Kolkata"
CACHE = Path(__file__).resolve().parent.parent / ".bench_cache"


def synth5(seed):
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"dash5_{seed}.pkl"
    if p.exists():
        return pd.read_pickle(p)
    rng = np.random.default_rng(7000 + seed)
    days = [d for d in pd.date_range("2025-06-02", periods=DAYS * 2, freq="D") if d.weekday() < 5][:DAYS]
    n = len(days) * BARS
    c = 500 * np.exp(np.cumsum(rng.normal(0, 0.0012, n)))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.0004, n))
    wick = np.abs(rng.normal(0, 0.0016, n)) * c
    h, l = np.maximum(o, c) + wick, np.minimum(o, c) - wick
    v = rng.integers(1000, 60000, n).astype(float)
    idx = pd.DatetimeIndex([d + pd.Timedelta(minutes=555 + 5 * k) for d in days for k in range(BARS)], tz=IST)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
    daily = df.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    pd.to_pickle((df, daily), p)
    return df, daily


def synth1d(seed):
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"dash1d_{seed}.pkl"
    if p.exists():
        return pd.read_pickle(p)
    rng = np.random.default_rng(9000 + seed)
    idx = pd.date_range("2020-01-01", periods=DDAYS, freq="B", tz=IST)
    c = 1000 * np.exp(np.cumsum(rng.normal(0.0004, 0.014, DDAYS)))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.003, DDAYS))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.006, DDAYS)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.006, DDAYS)))
    v = rng.integers(20000, 900000, DDAYS).astype(float)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
    pd.to_pickle(df, p)
    return df


def norm(x):
    """Round floats so the digest does not depend on the last bit of a float."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: norm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [norm(v) for v in x]
    if isinstance(x, (np.floating,)):
        return round(float(x), 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return x.isoformat()
    return x


def main():
    h = hashlib.sha256()
    syms = [f"SYN{i:02d}" for i in range(SYMS)]
    five = {s: synth5(zlib.crc32(s.encode()) % 1000) for s in syms}
    one = {s: synth1d(zlib.crc32(s.encode()) % 1000) for s in syms}
    nifty5 = synth5(999)
    nifty1d = synth1d(999)

    # 1. the smart-money read of a chart, on both engines the page runs
    for engine in (SM_SMC, SX_SMC):
        for s in syms:
            r = engine.read(five[s][0], 2, five[s][1])
            h.update(json.dumps(norm(r), sort_keys=True, default=str).encode())

    # 2. the strategy trades drawn on a chart
    LV.bars = lambda sym, tf: (nifty5[0] if sym == "NIFTY" else five[sym][0])
    LV.daily = lambda sym: (nifty1d if sym == "NIFTY" else one[sym])
    for s in syms:
        for tf in ("5m", "15m"):
            h.update(json.dumps(norm(LV.chart_trades(s, tf)), sort_keys=True, default=str).encode())

    # 3. the swing read of a daily chart
    S.B.load = lambda sym, tf: (nifty1d if sym == "NIFTY" else one.get(sym)) if tf == "1d" else None
    SW._load = lambda sym: one.get(sym)
    nifty = S.nifty_table()
    for s in syms:
        h.update(json.dumps(norm(SW.trades_for(s, CAND := SW.CAND["strat"], SW.CAND["exit"], nifty)), sort_keys=True, default=str).encode())

    print("symbols", SYMS, "digest", h.hexdigest()[:16])


if __name__ == "__main__":
    main()
