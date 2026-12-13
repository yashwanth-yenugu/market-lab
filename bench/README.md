# Offline workloads

The three benchmarks used to measure the hot paths with [fast-anything](https://github.com/EL4CTEO/fast-anything).
They generate deterministic synthetic bars into `.bench_cache/` on the first run (gitignored) and print a digest,
so the same digest before and after a change means the output did not move.

```sh
python3 bench/bench_intraday.py   # lab/features.build + lab/strategies + lab/engine.run_symbol
python3 bench/bench_swing.py      # lab/swing.nifty_table + run_symbol (what lab.setup runs after the download)
python3 bench/bench_dash.py       # sm/sx smc.read + lab.live.chart_trades + lab.swing_live.trades_for
```

Expected digests: `5fad6c19270891ad` (intraday, 12 symbols), `6f130b08276e63e2` (swing, 40 symbols),
`07a23b0680aa4e71` (dashboard, 8 symbols).

Each takes the number of synthetic symbols as its first argument, e.g. `python3 bench/bench_dash.py 24`.

To profile one with fast-anything, run it from the project root:

```sh
fast-anything scan --whole -- python3 bench/bench_dash.py
fast-anything prepare --native --focus 'sm/structure.py::[workload]'
# edit the copy it prints, then:
fast-anything verify --attempt a1
```

## C++ kernel

`native/swing.cpp` ports the swing backtest's exit stage (the walk in `lab/swing.py::follow` plus the per-signal
loop) to C++ and is called through `ctypes`, with no serialisation step. The backtest requires it: `install.sh` /
`install.bat` install a C++ compiler and build `native/libswing.so` (Windows: `native\swing.dll`), and
`lab/swing.py` rebuilds it once into the temp directory, cached by source mtime, if the library is missing.

```sh
bash native/build.sh          # optional: build native/libswing.so yourself
python3 bench/bench_swing.py # builds on first run, same digest either way
```
