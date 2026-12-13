#!/usr/bin/env bash
# Builds the optional C++ kernel used by lab/swing.py. Without this library the backtest uses the Python path.
set -e
cd "$(dirname "$0")"
${CXX:-g++} -O3 -std=c++17 -shared -fPIC -o libswing.so swing.cpp
echo "built native/libswing.so"
