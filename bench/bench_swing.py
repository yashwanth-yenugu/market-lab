"""Offline workload for the install-time swing backtest (lab/swing.py, run by lab.setup).

Synthetic daily bars for a Nifty-like index and N stocks -> lab.swing.nifty_table + run_symbol, the same
code install.sh runs after the download. No network, deterministic, prints a stable digest.
"""
import hashlib
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lab import swing as S          # noqa: E402

SYMS = int(sys.argv[1]) if len(sys.argv) > 1 else 40
DAYS = 1300                         # about five years of daily bars
IST = "Asia/Kolkata"
CACHE = Path(__file__).resolve().parent.parent / ".bench_cache"
_CACHE = {}


def synth(seed):
    """Bars come from a cache: generating them is harness cost, not project cost."""
    CACHE.mkdir(exist_ok=True)
    p = CACHE / f"swing1d_{seed}.pkl"
    if p.exists():
        return pd.read_pickle(p)
    rng = np.random.default_rng(5000 + seed)
    idx = pd.date_range("2020-01-01", periods=DAYS, freq="B", tz=IST)
    r = rng.normal(0.0004, 0.014, DAYS)
    c = 1000 * np.exp(np.cumsum(r))
    o = np.r_[c[0], c[:-1]] * (1 + rng.normal(0, 0.003, DAYS))
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.006, DAYS)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.006, DAYS)))
    v = rng.integers(20000, 900000, DAYS).astype(float)
    df = pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "volume": v}, index=idx)
    pd.to_pickle(df, p)
    return df


def loader(sym, tf):
    """Stand-in for lab.bars.load: the same call, from memory instead of the pickles on disk."""
    if tf != "1d":
        return None
    if sym not in _CACHE:
        _CACHE[sym] = synth(zlib.crc32(sym.encode()) % 10000)
    return _CACHE[sym]


def digest(rows):
    """One CSV pass over the trade table: cheap, and it covers every column."""
    return hashlib.sha256(pd.DataFrame(rows, columns=S.COLS).to_csv(index=False).encode()).hexdigest()[:16]


def main():
    S.B.load = loader
    nifty = S.nifty_table()
    rows = []
    for i in range(SYMS):
        rows += S.run_symbol(f"SYN{i:03d}", nifty)
    print(len(rows), "trades", digest(rows), "symbols", SYMS)


if __name__ == "__main__":
    main()
