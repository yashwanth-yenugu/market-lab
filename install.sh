#!/bin/bash
# One-time install on Mac / Linux: creates a private Python environment in .venv, installs the libraries,
# then downloads your own data and runs the backtest (10-20 minutes). Nothing is sent anywhere.
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || true)
if [ -z "$PY" ]; then echo "Python 3.10+ is needed: https://www.python.org/downloads/"; exit 1; fi
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10 or newer is needed"'
"$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
# Optional: the C++ kernel for the backtest (native/swing.cpp). Without a compiler the Python path runs; the
# result is the same either way, only slower.
CXX_BIN="${CXX:-}"
[ -n "$CXX_BIN" ] || CXX_BIN=$(command -v g++ || command -v clang++ || true)
if [ -n "$CXX_BIN" ]; then
  if ( cd native && "$CXX_BIN" -O3 -std=c++17 -shared -fPIC -o libswing.so swing.cpp ) >/dev/null 2>&1; then
    echo "C++ backtest kernel: built (native/libswing.so)"
  else
    echo "C++ backtest kernel: build failed, the Python path will be used"
  fi
else
  echo "C++ backtest kernel: no C++ compiler found, the Python path will be used"
fi
mkdir -p data
.venv/bin/python -m lab.setup
echo
echo "Installed. Start it any time with:  ./run.sh"
