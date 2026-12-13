#!/bin/bash
# One-time install on Mac / Linux: creates a private Python environment in .venv, installs the libraries,
# then downloads your own data and runs the backtest (10-20 minutes). Nothing is sent anywhere.
set -e
cd "$(dirname "$0")"
PY=$(command -v python3 || true)
if [ -z "$PY" ]; then echo "Python 3.10+ is needed: https://www.python.org/downloads/"; exit 1; fi
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10 or newer is needed"'

# The swing backtest runs on the C++ kernel in native/swing.cpp, so a C++ compiler is part of the install.
CXX_BIN="${CXX:-}"
[ -n "$CXX_BIN" ] || CXX_BIN=$(command -v g++ || command -v clang++ || true)
if [ -z "$CXX_BIN" ]; then
  echo "Installing a C++ compiler (g++)..."
  SUDO=""
  [ "$(id -u)" -eq 0 ] || SUDO="sudo"
  if command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update -qq && $SUDO apt-get install -y g++
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf install -y gcc-c++
  elif command -v yum >/dev/null 2>&1; then
    $SUDO yum install -y gcc-c++
  elif command -v pacman >/dev/null 2>&1; then
    $SUDO pacman -Sy --noconfirm gcc
  elif command -v zypper >/dev/null 2>&1; then
    $SUDO zypper install -y gcc-c++
  elif command -v brew >/dev/null 2>&1; then
    brew install gcc
  else
    echo "No C++ compiler found and no package manager to install one." >&2
    echo "Install g++ or clang++, then run this script again." >&2
    exit 1
  fi
  CXX_BIN=$(command -v g++ || command -v clang++ || true)
  if [ -z "$CXX_BIN" ]; then echo "Installing a C++ compiler failed. Install g++ or clang++ and try again." >&2; exit 1; fi
fi
echo "C++ compiler: $CXX_BIN"
( cd native && "$CXX_BIN" -O3 -std=c++17 -shared -fPIC -o libswing.so swing.cpp )
echo "C++ backtest kernel: built (native/libswing.so)"

"$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
mkdir -p data
.venv/bin/python -m lab.setup
echo
echo "Installed. Start it any time with:  ./run.sh"
