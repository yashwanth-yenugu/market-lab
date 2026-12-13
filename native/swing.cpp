// C++ port of the swing backtest's exit stage (lab/swing.py: follow + the per-signal loop).
//
// Python keeps the indicator features and the 23 strategy signals (numpy/pandas); this file replaces the part
// that is a pure numeric walk: for every signal, follow the trade bar by bar under one exit rule and emit the
// trade. Flat arrays cross the boundary through ctypes, so there is no serialisation step.
//
// Mode order must match EXITS in lab/swing.py: 0 trail3, 1 ema20, 2 rr2_20, 3 rr3_40, 4 time5, 5 time10, 6 mr5.

#include <cmath>
#include <cstdint>

namespace {

// Same walk as lab/swing.py::follow. Returns the exit bar and exit price in *oj / *px.
inline void follow(const double* o, const double* h, const double* l, const double* c, const double* atr,
                   const double* sma5, const double* ema20, const int n, const int ie, const double stop,
                   const int mode, int* oj, double* px) {
    const double e = o[ie];
    const double r = e - stop;
    bool has_tgt = false;
    double tgt = 0.0;
    int maxd = 0;
    switch (mode) {
        case 0: maxd = 120; break;                                  // trail3
        case 1: maxd = 120; break;                                  // ema20
        case 2: maxd = 20; tgt = e + 2.0 * r; has_tgt = true; break; // rr2_20
        case 3: maxd = 40; tgt = e + 3.0 * r; has_tgt = true; break; // rr3_40
        case 4: maxd = 5; break;                                    // time5
        case 5: maxd = 10; break;                                   // time10
        default: maxd = 10; break;                                  // mr5
    }
    double st = stop;
    double peak = e;
    const int end = (n < ie + maxd) ? n : ie + maxd;
    for (int j = ie; j < end; ++j) {
        if (j > ie && o[j] <= st) { *oj = j; *px = o[j]; return; }   // gapped through the stop
        if (l[j] <= st) { *oj = j; *px = st; return; }
        if (has_tgt && h[j] >= tgt) {
            *oj = j;
            *px = (j > ie) ? (tgt > o[j] ? tgt : o[j]) : tgt;
            return;
        }
        if (mode == 6 && c[j] > sma5[j]) { *oj = j; *px = c[j]; return; }
        if (mode == 1 && c[j] < ema20[j] && j > ie) { *oj = j; *px = c[j]; return; }
        if (mode == 0) {
            peak = peak > c[j] ? peak : c[j];
            if (peak >= e + r) st = st > e ? st : e;
            const double t = peak - 3.0 * atr[j];
            st = st > t ? st : t;
        }
    }
    const int j = (n - 1 < ie + maxd - 1) ? n - 1 : ie + maxd - 1;
    *oj = j;
    *px = c[j];
}

}  // namespace

extern "C" {

// One (symbol, strategy, exit) pass. `out` receives up to `max_rows` rows of 11 doubles:
//   ie, j, days, gross%, net%, R, risk%, mkt_up, rs63, roc126, value_cr
// Returns the number of rows written.
int swing_run(const int n,
              const double* o, const double* h, const double* l, const double* c,
              const double* atr, const double* sma5, const double* ema20,
              const double* vavg, const double* roc126, const double* rs63,
              const std::uint8_t* mkt_up, const int* badc,
              const int* idx, const int nidx, const double* stop,
              const int mode, const double cost, const int start,
              double* out, const int max_rows) {
    int kept = 0;
    long long busy = -1;
    for (int t = 0; t < nidx; ++t) {
        const int i = idx[t];
        if (i < start) continue;
        const int ie = i + 1;
        if (ie >= n - 1 || (long long)ie <= busy || !std::isfinite(stop[i])) continue;
        const double e = o[ie];
        const double r = e - stop[i];
        if (r <= 0.0 || r / e > 0.25) continue;
        const int lo = i - 5 > 0 ? i - 5 : 0;
        if (badc[ie + 1] - badc[lo] > 0) continue;
        int j = 0;
        double px = 0.0;
        follow(o, h, l, c, atr, sma5, ema20, n, ie, stop[i], mode, &j, &px);
        if (badc[j + 1] - badc[ie] > 0) continue;
        busy = j;
        if (kept >= max_rows) break;
        const double g = (px - e) / e;
        double* row = out + 11 * (size_t)kept;
        row[0] = (double)ie;
        row[1] = (double)j;
        row[2] = (double)(j - ie + 1);
        row[3] = g * 100.0;
        row[4] = (g - cost) * 100.0;
        row[5] = (g - cost) * e / r;
        row[6] = r / e * 100.0;
        row[7] = (double)mkt_up[i];
        row[8] = rs63[i];
        row[9] = roc126[i];
        row[10] = std::isfinite(vavg[i]) ? c[i] * vavg[i] / 1e7 : std::nan("");
        ++kept;
    }
    return kept;
}

// One (symbol, strategy) pass for every exit rule at once: rows carry their mode, so the boundary is crossed
// once per strategy instead of once per (strategy, exit).
int swing_run_all(const int n,
                  const double* o, const double* h, const double* l, const double* c,
                  const double* atr, const double* sma5, const double* ema20,
                  const double* vavg, const double* roc126, const double* rs63,
                  const std::uint8_t* mkt_up, const int* badc,
                  const int* idx, const int nidx, const double* stop,
                  const int* modes, const int nmodes, const double cost, const int start,
                  double* out, const int max_rows) {
    int kept = 0;
    for (int mi = 0; mi < nmodes; ++mi) {
        const int mode = modes[mi];
        long long busy = -1;
        for (int t = 0; t < nidx; ++t) {
            const int i = idx[t];
            if (i < start) continue;
            const int ie = i + 1;
            if (ie >= n - 1 || (long long)ie <= busy || !std::isfinite(stop[i])) continue;
            const double e = o[ie];
            const double r = e - stop[i];
            if (r <= 0.0 || r / e > 0.25) continue;
            const int lo = i - 5 > 0 ? i - 5 : 0;
            if (badc[ie + 1] - badc[lo] > 0) continue;
            int j = 0;
            double px = 0.0;
            follow(o, h, l, c, atr, sma5, ema20, n, ie, stop[i], mode, &j, &px);
            if (badc[j + 1] - badc[ie] > 0) continue;
            busy = j;
            if (kept >= max_rows) return kept;
            const double g = (px - e) / e;
            double* row = out + 12 * (size_t)kept;
            row[0] = (double)mode;
            row[1] = (double)ie;
            row[2] = (double)j;
            row[3] = (double)(j - ie + 1);
            row[4] = g * 100.0;
            row[5] = (g - cost) * 100.0;
            row[6] = (g - cost) * e / r;
            row[7] = r / e * 100.0;
            row[8] = (double)mkt_up[i];
            row[9] = rs63[i];
            row[10] = roc126[i];
            row[11] = std::isfinite(vavg[i]) ? c[i] * vavg[i] / 1e7 : std::nan("");
            ++kept;
        }
    }
    return kept;
}

}  // extern "C"
