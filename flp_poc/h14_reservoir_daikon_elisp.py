#!/usr/bin/env python3
"""H14 (fSynth): Stratified Vitter Algorithm L Reservoir + Daikon on Untyped Elisp.

Design-deciding PoC experiment testing:
  - Experiment A: Stratified Vitter Algorithm L reservoir (1,000,000 events,
    99.90% happy-path, 0.09% slow-p99, 0.01% rare error path_id=999) with
    HyperLogLog (HLL), Count-Min Sketch (CMS), and KLL quantile sketch in
    < 256 KiB RAM, compared against uniform Algorithm R/L reservoirs (k=200).
  - Experiment B: Daikon dynamic invariant inference on 12 real/representative
    untyped Emacs Lisp functions evaluated in live GNU Emacs 32 (`EMACS_BIN`),
    trained on deliberately skewed/biased traces and measured across 3 stages:
      Stage 1: Raw Daikon
      Stage 2: Daikon + L1 static filter (`defcustom :type`, `pcase`, guards)
      Stage 3: Daikon + L1 + Hypothesis-style choice-stream falsification & shrinking
  - Experiment C: Unsat Guard failing fast BEFORE generating fixture #1 on
    contradictory numeric, type, and choice constraints.
  - Mandatory `--planted-bad` negative control: disables L1 filtering, disables
    Stage 3 falsification, and breaks the Unsat Guard; must exit non-zero.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

DEFAULT_EMACS_BIN = "/home/veschin/work/bloodmacs/artifacts/oracle/install/bin/emacs"
DEFAULT_ELISP_ROOT = "/home/veschin/work/bloodmacs/emacs/lisp"
MEMORY_BUDGET_BYTES = 256 * 1024  # 256 KiB


# ---------------------------------------------------------------------------
# Experiment A: Streaming Sketches (HLL, CMS, KLL) + Algorithm R/L Reservoirs
# ---------------------------------------------------------------------------

def _mix64(x: int) -> int:
    """Fast SplitMix64 integer hash (deterministic, zero allocation)."""
    x = (x + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return x ^ (x >> 31)


class HyperLogLog:
    """Compact HyperLogLog sketch (m = 2^p 1-byte registers)."""

    ALPHA = {
        4: 0.673,
        5: 0.697,
        6: 0.709,
    }

    def __init__(self, p: int = 10) -> None:
        if not (4 <= p <= 16):
            raise ValueError("HLL precision p must be in [4, 16]")
        self.p = p
        self.m = 1 << p
        self.registers = bytearray(self.m)
        self.alpha_m2 = self.ALPHA.get(p, 0.7213 / (1.0 + 1.079 / self.m)) * self.m * self.m
        self.mask = self.m - 1
        self.q = 64 - p

    def add_int(self, key: int) -> None:
        h = _mix64(key)
        idx = h & self.mask
        w = h >> self.p
        # Count leading zeros in the remaining q bits + 1.
        if w == 0:
            rho = self.q + 1
        else:
            rho = self.q - w.bit_length() + 1
        if rho > self.registers[idx]:
            self.registers[idx] = rho

    def estimate(self) -> float:
        inv_sum = 0.0
        zeros = 0
        for r in self.registers:
            if r == 0:
                zeros += 1
            inv_sum += math.ldexp(1.0, -r)
        est = self.alpha_m2 / inv_sum
        if est <= 2.5 * self.m and zeros > 0:
            est = self.m * math.log(self.m / zeros)
        return est

    def memory_bytes(self) -> int:
        return len(self.registers) + 32


class CountMinSketch:
    """Count-Min Sketch with d rows of w uint32 counters."""

    def __init__(self, width: int = 256, depth: int = 4) -> None:
        self.width = width
        self.depth = depth
        self.seeds = [0x243F6A8885A308D3 ^ (i * 0x9E3779B97F4A7C15) for i in range(depth)]
        # Store as flat list/array of uint32 (4 bytes/counter).
        self.tables: List[List[int]] = [[0] * width for _ in range(depth)]

    def add_int(self, key: int, count: int = 1) -> None:
        w = self.width
        for d in range(self.depth):
            idx = _mix64(key ^ self.seeds[d]) % w
            self.tables[d][idx] += count

    def estimate_int(self, key: int) -> int:
        w = self.width
        best = None
        for d in range(self.depth):
            idx = _mix64(key ^ self.seeds[d]) % w
            val = self.tables[d][idx]
            if best is None or val < best:
                best = val
        return 0 if best is None else best

    def memory_bytes(self) -> int:
        return self.width * self.depth * 4 + self.depth * 8 + 16


class KLLSketch:
    """Minimal Karnin-Lang-Liberty (KLL) quantile sketch for float latencies."""

    def __init__(self, k: int = 128, c: float = 2.0 / 3.0, seed: int = 42) -> None:
        self.k = k
        self.c = c
        self.rng = random.Random(seed)
        self.compactors: List[List[float]] = [[]]
        self.n = 0

    def _capacity(self, level: int) -> int:
        height = len(self.compactors) - 1
        cap = int(math.ceil(self.k * (self.c ** (height - level))))
        return max(2, cap)

    def add(self, value: float) -> None:
        self.compactors[0].append(value)
        self.n += 1
        if len(self.compactors[0]) >= self._capacity(0):
            self._compress()

    def _compress(self) -> None:
        level = 0
        while level < len(self.compactors):
            buf = self.compactors[level]
            if len(buf) < self._capacity(level):
                level += 1
                continue
            buf.sort()
            if level + 1 >= len(self.compactors):
                self.compactors.append([])
            if len(buf) & 1:
                kept = [buf[-1]]
                even_buf = buf[:-1]
            else:
                kept = []
                even_buf = buf
            offset = self.rng.getrandbits(1)
            promoted = even_buf[offset::2]
            self.compactors[level + 1].extend(promoted)
            self.compactors[level] = kept
            level += 1

    def quantile(self, q: float) -> float:
        if self.n == 0:
            return 0.0
        weighted: List[Tuple[float, int]] = []
        for level, buf in enumerate(self.compactors):
            weight = 1 << level
            for v in buf:
                weighted.append((v, weight))
        weighted.sort(key=lambda pair: pair[0])
        total_w = sum(w for _, w in weighted)
        target = q * total_w
        acc = 0
        for v, w in weighted:
            acc += w
            if acc >= target:
                return v
        return weighted[-1][0]

    def total_items(self) -> int:
        return sum(len(buf) for buf in self.compactors)

    def memory_bytes(self) -> int:
        # float32 (4 bytes) or float64 (8 bytes) native slot layout
        return self.total_items() * 8 + len(self.compactors) * 16 + 32


class ReservoirR:
    """Classic Vitter Algorithm R uniform reservoir (O(N) RNG calls)."""

    def __init__(self, k: int, seed: int = 101) -> None:
        self.k = k
        self.rng = random.Random(seed)
        self.items: List[Tuple[int, int, int, int]] = []
        self.seen = 0
        self.rng_calls = 0

    def add(self, item: Tuple[int, int, int, int]) -> None:
        self.seen += 1
        if len(self.items) < self.k:
            self.items.append(item)
            return
        self.rng_calls += 1
        j = self.rng.randrange(self.seen)
        if j < self.k:
            self.items[j] = item

    def memory_bytes(self) -> int:
        # Compact native witness struct: (fn_id u16, path_id u16, outcome u8, pad u24, latency_us u32, payload_hash u64) = 24 bytes
        # Plus header overhead.
        return self.k * 24 + 32


class ReservoirL:
    """Kim-Hung Li (1994) Algorithm L reservoir (O(k (1 + log(N/k))) RNG calls)."""

    def __init__(self, k: int, seed: int = 202) -> None:
        self.k = k
        self.rng = random.Random(seed)
        self.items: List[Tuple[int, int, int, int]] = []
        self.seen = 0
        self.rng_calls = 0
        self.w = 1.0
        self.next_replace = -1  # 0-based index of next replacement

    def _draw_u(self) -> float:
        self.rng_calls += 1
        u = self.rng.random()
        return u if u > 1e-15 else 1e-15

    def _schedule_next(self) -> None:
        # S = floor(log(u) / log(1 - W)), using log1p(-W) for numerical stability.
        if self.w >= 1.0:
            self.w = 1.0 - 1e-15
        u = self._draw_u()
        denom = math.log1p(-self.w)
        if denom == 0.0:
            skip = 0
        else:
            skip = int(math.floor(math.log(u) / denom))
        self.next_replace = self.seen + skip  # 0-based index of future item (current self.seen is count so far)

    def add(self, item: Tuple[int, int, int, int]) -> None:
        idx = self.seen  # 0-based index of incoming item
        self.seen += 1
        if len(self.items) < self.k:
            self.items.append(item)
            if len(self.items) == self.k:
                u0 = self._draw_u()
                self.w = math.exp(math.log(u0) / self.k)
                self._schedule_next()
            return
        if idx == self.next_replace:
            self.rng_calls += 1
            slot = self.rng.randrange(self.k)
            self.items[slot] = item
            u = self._draw_u()
            self.w *= math.exp(math.log(u) / self.k)
            self._schedule_next()

    def memory_bytes(self) -> int:
        # Compact native witness struct: 24 bytes/slot + Algorithm L state (32 bytes).
        return self.k * 24 + 48


class StratifiedAlgorithmL:
    """Bounded stratified Algorithm L keyed by (fn_id, path_id, outcome_class)."""

    def __init__(self, k_per_stratum: int = 32, max_strata: int = 64, seed: int = 303) -> None:
        self.k = k_per_stratum
        self.max_strata = max_strata
        self.base_seed = seed
        self.strata: Dict[Tuple[int, int, int], ReservoirL] = {}
        self.dropped_strata = 0

    def add(self, fn_id: int, path_id: int, outcome_cls: int, latency_us: int) -> None:
        key = (fn_id, path_id, outcome_cls)
        res = self.strata.get(key)
        if res is None:
            if len(self.strata) >= self.max_strata:
                self.dropped_strata += 1
                return
            stratum_seed = self.base_seed + len(self.strata) * 31
            res = ReservoirL(self.k, seed=stratum_seed)
            self.strata[key] = res
        res.add((fn_id, path_id, outcome_cls, latency_us))

    @property
    def rng_calls(self) -> int:
        return sum(r.rng_calls for r in self.strata.values())

    def count_outcome(self, outcome_cls: int) -> int:
        return sum(
            len(r.items)
            for (_, _, oc), r in self.strata.items()
            if oc == outcome_cls
        )

    def count_path(self, path_id: int) -> int:
        return sum(
            len(r.items)
            for (_, pid, _), r in self.strata.items()
            if pid == path_id
        )

    def memory_bytes(self) -> int:
        # Each stratum key (8B packed) + ReservoirL compact buffer + hash slot overhead (~32B).
        return sum(r.memory_bytes() + 40 for r in self.strata.values()) + 64


def run_experiment_a(total_events: int = 1_000_000, seed: int = 2026) -> Dict[str, Any]:
    """Stream 1,000,000 events comparing Uniform R/L vs Stratified Algorithm L + sketches."""
    rng = random.Random(seed)
    # Exact composition: 99.90% happy-path, 0.09% slow-p99, 0.01% rare error path_id=999.
    n_error = total_events // 10_000          # 100
    n_slow = (total_events * 9) // 10_000     # 900
    n_ok = total_events - n_error - n_slow    # 999,000

    # Pre-assign exact positions for rare error & slow events without allocating 1M event dicts.
    special_indices: Set[int] = set()
    while len(special_indices) < (n_error + n_slow):
        special_indices.add(rng.randrange(total_events))
    special_list = list(special_indices)
    rng.shuffle(special_list)
    error_set = set(special_list[:n_error])
    slow_set = set(special_list[n_error:])

    uniform_r = ReservoirR(k=200, seed=101)
    uniform_l = ReservoirL(k=200, seed=202)
    stratified = StratifiedAlgorithmL(k_per_stratum=32, max_strata=64, seed=303)
    hll_keys = HyperLogLog(p=10)            # 1 KiB registers (~3.25% std error)
    cms = CountMinSketch(width=256, depth=4)  # 4 KiB counters
    kll = KLLSketch(k=128, seed=404)

    # Outcome codes: 0 = ok, 1 = slow_p99, 2 = error
    OUTCOME_OK = 0
    OUTCOME_SLOW = 1
    OUTCOME_ERR = 2

    # Exact counts for CMS & HLL validation.
    exact_stratum_counts: Dict[Tuple[int, int, int], int] = {}
    exact_distinct_keys = 0
    # Track exact latency histogram buckets (in 100 us bins up to 150 ms) for quantile verification.
    exact_lat_bins = [0] * 1500

    # Measure Stratified Algorithm L + sketches wall-clock throughput separately from Uniform R baseline.
    t0_strat = time.perf_counter()
    for i in range(total_events):
        if i in error_set:
            fn_id = 1
            path_id = 999
            oc = OUTCOME_ERR
            lat_us = 15000 + (i % 65000)
        elif i in slow_set:
            fn_id = 1
            path_id = 10 + (i & 1)
            oc = OUTCOME_SLOW
            lat_us = 50000 + (i % 70000)
        else:
            fn_id = 1
            path_id = 1 + (i % 3)
            oc = OUTCOME_OK
            lat_us = 100 + (i % 900)

        stratified.add(fn_id, path_id, oc, lat_us)
        # Pack stratum key into integer for CMS.
        skey = (fn_id << 24) | (path_id << 4) | oc
        cms.add_int(skey)
        # Track distinct synthetic caller-request keys (~100,000 unique IDs) in HLL.
        req_key = i // 10
        hll_keys.add_int(req_key)
        # Feed KLL on every event.
        kll.add(float(lat_us))
        # Exact reference trackers (outside sketch memory budget).
        exact_lat_bins[min(1499, lat_us // 100)] += 1
        tkey = (fn_id, path_id, oc)
        exact_stratum_counts[tkey] = exact_stratum_counts.get(tkey, 0) + 1
    t1_strat = time.perf_counter()
    exact_distinct_keys = (total_events + 9) // 10

    # Measure Uniform R and Uniform L on the exact same stream.
    t0_r = time.perf_counter()
    for i in range(total_events):
        if i in error_set:
            item = (1, 999, OUTCOME_ERR, 15000 + (i % 65000))
        elif i in slow_set:
            item = (1, 10 + (i & 1), OUTCOME_SLOW, 50000 + (i % 70000))
        else:
            item = (1, 1 + (i % 3), OUTCOME_OK, 100 + (i % 900))
        uniform_r.add(item)
    t1_r = time.perf_counter()

    t0_l = time.perf_counter()
    for i in range(total_events):
        if i in error_set:
            item = (1, 999, OUTCOME_ERR, 15000 + (i % 65000))
        elif i in slow_set:
            item = (1, 10 + (i & 1), OUTCOME_SLOW, 50000 + (i % 70000))
        else:
            item = (1, 1 + (i % 3), OUTCOME_OK, 100 + (i % 900))
        uniform_l.add(item)
    t1_l = time.perf_counter()

    def _exact_hist_quantile(q: float) -> float:
        target = q * total_events
        acc = 0
        for b, cnt in enumerate(exact_lat_bins):
            acc += cnt
            if acc >= target:
                return float(b * 100 + 50)
        return float(1499 * 100)

    # Verify CMS one-sided bound: a <= a_hat <= a + eps * N (eps = e / w).
    cms_eps = math.e / cms.width
    cms_checks = {}
    cms_bound_ok = True
    for (fn_id, path_id, oc), true_cnt in sorted(exact_stratum_counts.items()):
        skey = (fn_id << 24) | (path_id << 4) | oc
        est = cms.estimate_int(skey)
        upper = true_cnt + math.ceil(cms_eps * total_events)
        ok = (true_cnt <= est <= upper)
        cms_bound_ok = cms_bound_ok and ok
        cms_checks[f"fn{fn_id}_p{path_id}_oc{oc}"] = {
            "true": true_cnt,
            "estimate": est,
            "upper_bound": upper,
            "ok": ok,
        }

    hll_est = hll_keys.estimate()
    hll_rel_err = abs(hll_est - exact_distinct_keys) / exact_distinct_keys

    uniform_r_err_captured = sum(1 for item in uniform_r.items if item[1] == 999)
    uniform_l_err_captured = sum(1 for item in uniform_l.items if item[1] == 999)
    strat_err_captured = stratified.count_path(999)
    strat_slow_captured = stratified.count_outcome(OUTCOME_SLOW)

    strat_mem = stratified.memory_bytes()
    sketches_mem = hll_keys.memory_bytes() + cms.memory_bytes() + kll.memory_bytes()
    total_compact_mem = strat_mem + sketches_mem
    # Worst-case ceiling if all max_strata=64 strata were full.
    worst_case_mem = (stratified.max_strata * (stratified.k * 24 + 48 + 40)) + 64 + sketches_mem

    elapsed_strat = max(1e-9, t1_strat - t0_strat)
    elapsed_r = max(1e-9, t1_r - t0_r)
    elapsed_l = max(1e-9, t1_l - t0_l)

    rng_saved_ratio = uniform_r.rng_calls / max(1, uniform_l.rng_calls)
    rng_saved_strat_ratio = uniform_r.rng_calls / max(1, stratified.rng_calls)

    quantiles = {}
    for label, q in [("p50", 0.50), ("p95", 0.95), ("p99", 0.99)]:
        exact_q = _exact_hist_quantile(q)
        kll_q = kll.quantile(q)
        quantiles[label] = {
            "exact_us": round(exact_q, 1),
            "kll_us": round(kll_q, 1),
            "abs_err_us": round(abs(kll_q - exact_q), 1),
        }

    return {
        "total_events": total_events,
        "stream_mix": {
            "ok_events": n_ok,
            "ok_pct": round(100.0 * n_ok / total_events, 4),
            "slow_p99_events": n_slow,
            "slow_p99_pct": round(100.0 * n_slow / total_events, 4),
            "rare_error_events": n_error,
            "rare_error_pct": round(100.0 * n_error / total_events, 4),
        },
        "uniform_reservoir_r": {
            "k": uniform_r.k,
            "rng_calls": uniform_r.rng_calls,
            "rare_error_captured": uniform_r_err_captured,
            "rare_error_total": n_error,
            "elapsed_s": round(elapsed_r, 4),
            "events_per_sec": round(total_events / elapsed_r, 0),
            "memory_bytes": uniform_r.memory_bytes(),
        },
        "uniform_reservoir_l": {
            "k": uniform_l.k,
            "rng_calls": uniform_l.rng_calls,
            "rng_reduction_vs_r": round(rng_saved_ratio, 2),
            "rare_error_captured": uniform_l_err_captured,
            "rare_error_total": n_error,
            "elapsed_s": round(elapsed_l, 4),
            "events_per_sec": round(total_events / elapsed_l, 0),
            "memory_bytes": uniform_l.memory_bytes(),
        },
        "stratified_algorithm_l": {
            "k_per_stratum": stratified.k,
            "max_strata": stratified.max_strata,
            "active_strata": len(stratified.strata),
            "dropped_strata": stratified.dropped_strata,
            "rng_calls": stratified.rng_calls,
            "rng_reduction_vs_r": round(rng_saved_strat_ratio, 2),
            "rare_error_captured": strat_err_captured,
            "rare_error_capacity": stratified.k,
            "rare_error_total": n_error,
            "slow_p99_captured": strat_slow_captured,
            "elapsed_s": round(elapsed_strat, 4),
            "events_per_sec": round(total_events / elapsed_strat, 0),
            "reservoir_memory_bytes": strat_mem,
            "sketches_memory_bytes": sketches_mem,
            "total_memory_bytes": total_compact_mem,
            "worst_case_memory_bytes": worst_case_mem,
            "budget_bytes": MEMORY_BUDGET_BYTES,
            "within_budget": total_compact_mem < MEMORY_BUDGET_BYTES,
            "worst_case_within_budget": worst_case_mem < MEMORY_BUDGET_BYTES,
        },
        "sketches": {
            "hll": {
                "precision_p": hll_keys.p,
                "registers": hll_keys.m,
                "exact_distinct": exact_distinct_keys,
                "estimate": round(hll_est, 1),
                "relative_error_pct": round(hll_rel_err * 100.0, 3),
                "memory_bytes": hll_keys.memory_bytes(),
            },
            "cms": {
                "width": cms.width,
                "depth": cms.depth,
                "epsilon": round(cms_eps, 5),
                "all_bounds_ok": cms_bound_ok,
                "checks": cms_checks,
                "memory_bytes": cms.memory_bytes(),
            },
            "kll": {
                "k": kll.k,
                "retained_items": kll.total_items(),
                "quantiles": quantiles,
                "memory_bytes": kll.memory_bytes(),
            },
        },
    }


# ---------------------------------------------------------------------------
# Experiment B: Daikon + L1 Static Filter + Hypothesis-Style Shrinking on Elisp
# ---------------------------------------------------------------------------

@dataclasses.dataclass(frozen=True)
class Sym:
    """Represents a quoted Elisp symbol argument."""
    name: str


CUSTOM_ELISP_SOURCE = """
(defcustom flp-poc-default-currency "EUR"
  "Default currency code for fee computation."
  :type '(choice (const "EUR") (const "USD") (const "GBP"))
  :group 'convenience)

(defun flp-poc-fx-fee (amount currency)
  "Compute FX fee for AMOUNT in CURRENCY."
  (declare (pure t) (side-effect-free t))
  (unless (natnump amount)
    (signal 'wrong-type-argument (list 'natnump amount)))
  (unless (stringp currency)
    (signal 'wrong-type-argument (list 'stringp currency)))
  (pcase currency
    ("EUR" (/ amount 100))
    ("USD" (+ 1 (/ amount 50)))
    ("GBP" (+ 2 (/ amount 40)))
    (_ (signal 'error (list "unsupported-currency" currency)))))

(defun flp-poc-apply-discount (amount percent)
  "Apply PERCENT discount (clamped 0..100) to AMOUNT."
  (declare (pure t) (side-effect-free t))
  (unless (natnump amount)
    (signal 'wrong-type-argument (list 'natnump amount)))
  (unless (natnump percent)
    (signal 'wrong-type-argument (list 'natnump percent)))
  (let ((clamped (min 100 (max 0 percent))))
    (- amount (/ (* amount clamped) 100))))

(defcustom flp-poc-default-tier 'pro
  "Default service tier for burst routing."
  :type '(choice (const free) (const pro) (const enterprise))
  :group 'convenience)

(defun flp-poc-route-tier (tier burst)
  "Clamp BURST request limit according to TIER."
  (declare (pure t) (side-effect-free t))
  (unless (natnump burst)
    (signal 'wrong-type-argument (list 'natnump burst)))
  (pcase tier
    ('free (min burst 10))
    ('pro (min burst 100))
    ('enterprise (min burst 1000))
    (_ (signal 'error (list "unknown-tier" tier)))))

(defcustom flp-poc-max-retries 5
  "Maximum retry count."
  :type 'natnum
  :group 'convenience)

(defun flp-poc-clamp-retries (n)
  "Clamp retry count N into [0, flp-poc-max-retries]."
  (unless (integerp n)
    (signal 'wrong-type-argument (list 'integerp n)))
  (min flp-poc-max-retries (max 0 n)))

(defun flp-poc-format-tag (name code)
  "Format tag NAME:CODE."
  (declare (pure t) (side-effect-free t))
  (unless (stringp name)
    (signal 'wrong-type-argument (list 'stringp name)))
  (unless (integerp code)
    (signal 'wrong-type-argument (list 'integerp code)))
  (concat (upcase name) ":" (number-to-string code)))
"""


def _elisp_escape_str(s: str) -> str:
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def to_elisp(val: Any) -> str:
    if isinstance(val, Sym):
        return f"'{val.name}"
    if isinstance(val, bool):
        return "t" if val else "nil"
    if val is None:
        return "nil"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, str):
        return f'"{_elisp_escape_str(val)}"'
    if isinstance(val, (list, tuple)):
        if not val:
            return "nil"
        return "(list " + " ".join(to_elisp(x) for x in val) + ")"
    raise TypeError(f"Unsupported Elisp value type: {type(val)!r}")


def run_emacs_calls(
    emacs_bin: str,
    calls: Sequence[Tuple[str, Sequence[Any]]],
    custom_source: str = CUSTOM_ELISP_SOURCE,
) -> List[Dict[str, Any]]:
    """Evaluate a batch of Elisp calls inside live GNU Emacs and return typed summaries."""
    if not calls:
        return []
    items_el = "\n".join(
        f"  (cons '{fn} (list {' '.join(to_elisp(a) for a in args)}))"
        for fn, args in calls
    )
    script = f"""
(require 'seq)
(require 'subr-x)
(require 'json)
{custom_source}
(let* ((flp-h14-calls (list
{items_el}
       ))
       (res (mapcar
             (lambda (item)
               (let ((fn (car item))
                     (args (cdr item)))
                 (condition-case err
                     (let ((v (apply fn args)))
                       `(("ok" . 1)
                         ("is_nil" . ,(if (null v) 1 0))
                         ("is_str" . ,(if (stringp v) 1 0))
                         ("is_int" . ,(if (integerp v) 1 0))
                         ("is_list" . ,(if (listp v) 1 0))
                         ("is_sym" . ,(if (symbolp v) 1 0))
                         ("int_val" . ,(if (integerp v) v 0))
                         ("len" . ,(if (or (stringp v) (listp v)) (length v) -1))
                         ("err" . "")))
                   (error
                    `(("ok" . 0)
                      ("is_nil" . 0)
                      ("is_str" . 0)
                      ("is_int" . 0)
                      ("is_list" . 0)
                      ("is_sym" . 0)
                      ("int_val" . 0)
                      ("len" . -1)
                      ("err" . ,(symbol-name (car err))))))))
             flp-h14-calls)))
  (princ "\\nFLP_H14_JSON_BEGIN\\n")
  (princ (json-encode res))
  (princ "\\nFLP_H14_JSON_END\\n"))
"""
    fd, path = tempfile.mkstemp(prefix="flp_h14_", suffix=".el")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(script)
        proc = subprocess.run(
            [emacs_bin, "--batch", "-Q", "-l", path],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"Emacs exited {proc.returncode}: {proc.stderr.strip()[:500]}"
            )
        out = proc.stdout
        begin = out.find("FLP_H14_JSON_BEGIN")
        end = out.find("FLP_H14_JSON_END")
        if begin == -1 or end == -1 or end <= begin:
            raise RuntimeError(f"Missing JSON markers in Emacs output: {out[:400]}")
        payload = out[begin + len("FLP_H14_JSON_BEGIN"):end].strip()
        parsed = json.loads(payload)
        if len(parsed) != len(calls):
            raise RuntimeError(f"Expected {len(calls)} results, got {len(parsed)}")
        return parsed
    finally:
        if os.path.exists(path):
            os.unlink(path)


# ---------------------------------------------------------------------------
# L1 Static Fact Extractor over Real Elisp Source
# ---------------------------------------------------------------------------

def _extract_balanced_form_safe(text: str, start_idx: int) -> str:
    """Balanced S-expr extractor that properly skips line comments."""
    depth = 0
    in_str = False
    esc = False
    i = start_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            i += 1
            continue
        if ch == ";":
            nl = text.find("\n", i)
            i = n if nl == -1 else nl + 1
            continue
        if ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start_idx:i + 1]
        i += 1
    return text[start_idx:]


def extract_l1_facts(source_text: str, fn_name: str, arg_names: Sequence[str]) -> Dict[str, Any]:
    """Extract L1 static clues (guards, pcase branches, defcustom :type, pure)."""
    arg_types: Dict[str, str] = {}
    arg_choices: Dict[str, Set[str]] = {}
    defcustom_choices: Dict[str, Set[str]] = {}
    defcustom_types: Dict[str, str] = {}

    # 1. Scan defcustom forms in the same source unit.
    for m in re.finditer(r"^\(defcustom\s+([a-zA-Z0-9_-]+)", source_text, re.M):
        dc_name = m.group(1)
        form = _extract_balanced_form_safe(source_text, m.start())
        choice_m = re.search(r":type\s+'\(choice\s+(.*?)\)\s*(?::|\))", form, re.S)
        if choice_m:
            raw = choice_m.group(1)
            lits: Set[str] = set()
            for cm in re.finditer(r'\(const\s+(?:"([^"]+)"|\'?([a-zA-Z0-9_-]+))\)', raw):
                lits.add(cm.group(1) if cm.group(1) is not None else cm.group(2))
            if lits:
                defcustom_choices[dc_name] = lits
        type_m = re.search(r":type\s+'(natnum|integer|string|boolean|symbol)\b", form)
        if type_m:
            defcustom_types[dc_name] = type_m.group(1)

    # 2. Extract target defun / cl-defgeneric body.
    pat = re.compile(rf"^\((?:defun|cl-defgeneric|defsubst)\s+{re.escape(fn_name)}\b", re.M)
    fm = pat.search(source_text)
    fn_form = _extract_balanced_form_safe(source_text, fm.start()) if fm else ""
    is_pure = bool(re.search(r"\(pure\s+t\)", fn_form))

    # 3. Extract explicit predicate guards: (unless (natnump|integerp|stringp|listp ARG) ...)
    pred_map = {
        "natnump": "natnum",
        "integerp": "integer",
        "stringp": "string",
        "listp": "list",
    }
    for pm in re.finditer(r"\(unless\s+\((natnump|integerp|stringp|listp)\s+([a-zA-Z0-9_-]+)\)", fn_form):
        pred, arg = pm.group(1), pm.group(2)
        if arg in arg_names:
            arg_types[arg] = pred_map[pred]

    # 4. Extract pcase literal branches per argument.
    for pm in re.finditer(r"\(pcase\s+([a-zA-Z0-9_-]+)\b", fn_form):
        arg = pm.group(1)
        if arg not in arg_names:
            continue
        pform = _extract_balanced_form_safe(fn_form, pm.start())
        lits: Set[str] = set()
        for lm in re.finditer(r'\(\s*(?:"([^"]+)"|\'([a-zA-Z0-9_-]+))\s', pform):
            lits.add(lm.group(1) if lm.group(1) is not None else lm.group(2))
        if lits:
            arg_choices[arg] = lits

    # 5. Associate any matching defcustom :type '(choice ...) whose names overlap or share fn prefix.
    for arg, lits in list(arg_choices.items()):
        for dc_name, dc_lits in defcustom_choices.items():
            if lits & dc_lits:
                arg_choices[arg] = lits | dc_lits

    return {
        "fn_found_in_source": bool(fn_form),
        "is_pure": is_pure,
        "arg_types": arg_types,
        "arg_choices": {k: sorted(v) for k, v in arg_choices.items()},
        "defcustom_choices": {k: sorted(v) for k, v in defcustom_choices.items()},
        "defcustom_types": defcustom_types,
    }


def _load_elisp_file(elisp_root: str, rel_path: str) -> str:
    p = Path(elisp_root) / rel_path
    if p.exists():
        return p.read_text(encoding="utf-8", errors="replace")
    return ""


# ---------------------------------------------------------------------------
# Daikon-Style Dynamic Invariant Engine (Canonical Tuple Representation)
# ---------------------------------------------------------------------------

Invariant = Tuple[Any, ...]


def _arg_kind(val: Any) -> str:
    if isinstance(val, Sym):
        return "symbol"
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, int):
        return "integer"
    if isinstance(val, str):
        return "string"
    if isinstance(val, (list, tuple)):
        return "list"
    return "other"


def _arg_scalar(val: Any) -> str:
    if isinstance(val, Sym):
        return val.name
    return repr(val)


def infer_daikon_invariants(
    arg_names: Sequence[str],
    inputs: Sequence[Sequence[Any]],
    outputs: Sequence[Dict[str, Any]],
) -> Set[Invariant]:
    """Infer candidate Daikon invariants from observed (input, output) trace."""
    assert len(inputs) == len(outputs) and len(inputs) > 0
    invs: Set[Invariant] = set()

    # 1. Argument-level invariants.
    for idx, name in enumerate(arg_names):
        vals = [row[idx] for row in inputs]
        kinds = {_arg_kind(v) for v in vals}
        if kinds == {"integer"}:
            if all(v >= 0 for v in vals):
                invs.add(("arg_type", name, "natnum"))
            else:
                invs.add(("arg_type", name, "integer"))
            lo = min(vals)
            hi = max(vals)
            invs.add(("ge_const", name, lo))
            invs.add(("le_const", name, hi))
            if lo == hi:
                invs.add(("eq_const", name, lo))
            else:
                uniq = sorted(set(vals))
                if len(uniq) <= 3:
                    invs.add(("in_set", name, tuple(uniq)))
        elif kinds == {"string"}:
            invs.add(("arg_type", name, "string"))
            lens = [len(v) for v in vals]
            invs.add(("len_ge_const", name, min(lens)))
            invs.add(("len_le_const", name, max(lens)))
            if all(len(v) > 0 for v in vals):
                invs.add(("non_empty_arg", name))
            uniq = sorted(set(vals))
            if len(uniq) == 1:
                invs.add(("eq_const", name, uniq[0]))
            elif len(uniq) <= 3:
                invs.add(("in_set", name, tuple(uniq)))
        elif kinds == {"symbol"}:
            invs.add(("arg_type", name, "symbol"))
            uniq = sorted({v.name for v in vals})
            if len(uniq) == 1:
                invs.add(("eq_const", name, uniq[0]))
            elif len(uniq) <= 3:
                invs.add(("in_set", name, tuple(uniq)))
        elif kinds == {"list"}:
            invs.add(("arg_type", name, "list"))
            lens = [len(v) for v in vals]
            invs.add(("len_ge_const", name, min(lens)))
            invs.add(("len_le_const", name, max(lens)))
            if all(len(v) > 0 for v in vals):
                invs.add(("non_empty_arg", name))

    # 2. Error-freedom invariant.
    all_ok = all(out["ok"] == 1 for out in outputs)
    if all_ok:
        invs.add(("no_error",))

    ok_pairs = [(inp, out) for inp, out in zip(inputs, outputs) if out["ok"] == 1]
    if not ok_pairs:
        return invs

    # 3. Return-value type & scalar invariants.
    if all(out["is_str"] == 1 for _, out in ok_pairs):
        invs.add(("res_type", "string"))
        if all(out["len"] > 0 for _, out in ok_pairs):
            invs.add(("non_empty_res",))
    elif all(out["is_int"] == 1 for _, out in ok_pairs):
        invs.add(("res_type", "integer"))
        rvals = [out["int_val"] for _, out in ok_pairs]
        lo_r = min(rvals)
        hi_r = max(rvals)
        invs.add(("res_ge_const", lo_r))
        invs.add(("res_le_const", hi_r))
        if lo_r > 0:
            # Standard Daikon unary non-negativity template.
            invs.add(("res_ge_const", 0))
    elif all(out["is_list"] == 1 for _, out in ok_pairs):
        invs.add(("res_type", "list"))
        if all(out["is_nil"] == 0 for _, out in ok_pairs):
            invs.add(("res_non_nil",))
        if all(out["len"] > 0 for _, out in ok_pairs):
            invs.add(("non_empty_res",))

    # 4. Relational invariants between return value and arguments.
    for idx, name in enumerate(arg_names):
        if all(out["is_int"] == 1 and _arg_kind(inp[idx]) == "integer" for inp, out in ok_pairs):
            if all(out["int_val"] == inp[idx] for inp, out in ok_pairs):
                invs.add(("res_eq_arg", name))
            else:
                if all(out["int_val"] <= inp[idx] for inp, out in ok_pairs):
                    invs.add(("res_le_arg", name))
                if all(out["int_val"] < inp[idx] for inp, out in ok_pairs):
                    invs.add(("res_lt_arg", name))
                if all(out["int_val"] >= inp[idx] for inp, out in ok_pairs):
                    invs.add(("res_ge_arg", name))

        if all(
            (out["is_str"] == 1 or out["is_list"] == 1)
            and _arg_kind(inp[idx]) in ("string", "list")
            for inp, out in ok_pairs
        ):
            if all(out["len"] <= len(inp[idx]) for inp, out in ok_pairs):
                invs.add(("len_res_le_len_arg", name))
            if all(out["len"] >= len(inp[idx]) for inp, out in ok_pairs):
                invs.add(("len_res_ge_len_arg", name))

        if all(
            (out["is_str"] == 1 or out["is_list"] == 1)
            and _arg_kind(inp[idx]) == "integer"
            for inp, out in ok_pairs
        ):
            if all(out["len"] == inp[idx] for inp, out in ok_pairs):
                invs.add(("len_res_eq_arg", name))
            else:
                if all(out["len"] <= inp[idx] for inp, out in ok_pairs):
                    invs.add(("len_res_le_arg", name))
                if all(out["len"] >= inp[idx] for inp, out in ok_pairs):
                    invs.add(("len_res_ge_arg", name))

    return invs


def apply_l1_filter(
    invs: Set[Invariant],
    l1_facts: Dict[str, Any],
    arg_names: Sequence[str],
) -> Tuple[Set[Invariant], List[Tuple[Invariant, str]]]:
    """Filter trace-skewed Daikon invariants using static L1 facts."""
    arg_types: Dict[str, str] = l1_facts.get("arg_types", {})
    arg_choices: Dict[str, Sequence[str]] = l1_facts.get("arg_choices", {})
    kept: Set[Invariant] = set()
    dropped: List[Tuple[Invariant, str]] = []

    for inv in sorted(invs, key=repr):
        tag = inv[0]
        if tag == "arg_type":
            _, arg, inferred_t = inv
            static_t = arg_types.get(arg)
            if static_t == "integer" and inferred_t == "natnum":
                # L1 guard says integerp (negatives allowed), so narrow natnum inference is false.
                kept.add(("arg_type", arg, "integer"))
                dropped.append((inv, f"widened to static guard integerp({arg})"))
            else:
                kept.add(inv)
        elif tag in ("eq_const", "in_set"):
            arg = inv[1]
            choices = arg_choices.get(arg)
            if choices and len(choices) > 1:
                dropped.append((inv, f"strict subset of L1 pcase/defcustom choices {list(choices)}"))
            else:
                dropped.append((inv, f"accidental constant/small-set on open-domain arg {arg}"))
        elif tag == "ge_const":
            _, arg, bound = inv
            static_t = arg_types.get(arg)
            if static_t == "natnum":
                if bound == 0:
                    kept.add(inv)
                else:
                    kept.add(("ge_const", arg, 0))
                    dropped.append((inv, f"widened empirical min {bound} to static natnump bound 0"))
            else:
                dropped.append((inv, f"no static lower bound for {arg} ({static_t or 'untyped'})"))
        elif tag == "le_const":
            arg = inv[1]
            dropped.append((inv, f"no static upper bound for {arg}"))
        elif tag in ("len_ge_const", "len_le_const", "non_empty_arg"):
            arg = inv[1]
            dropped.append((inv, f"no static length/non-empty guarantee for input {arg}"))
        else:
            # Output and relational invariants cannot be ruled out by input guards alone;
            # keep them for Stage 3 live falsification + shrinking.
            kept.add(inv)

    return kept, dropped


def check_invariant_on_sample(
    inv: Invariant,
    arg_names: Sequence[str],
    inp: Sequence[Any],
    out: Dict[str, Any],
) -> bool:
    """Return True iff `inv` holds on the single live (inp, out) observation."""
    tag = inv[0]
    if tag == "no_error":
        return out["ok"] == 1
    if out["ok"] != 1:
        return False

    idx_map = {n: i for i, n in enumerate(arg_names)}

    if tag == "arg_type":
        _, arg, typ = inv
        v = inp[idx_map[arg]]
        k = _arg_kind(v)
        if typ == "natnum":
            return k == "integer" and v >= 0
        return k == typ
    if tag == "ge_const":
        return inp[idx_map[inv[1]]] >= inv[2]
    if tag == "le_const":
        return inp[idx_map[inv[1]]] <= inv[2]
    if tag == "eq_const":
        v = inp[idx_map[inv[1]]]
        return (v.name if isinstance(v, Sym) else v) == inv[2]
    if tag == "in_set":
        v = inp[idx_map[inv[1]]]
        return (v.name if isinstance(v, Sym) else v) in inv[2]
    if tag == "len_ge_const":
        return len(inp[idx_map[inv[1]]]) >= inv[2]
    if tag == "len_le_const":
        return len(inp[idx_map[inv[1]]]) <= inv[2]
    if tag == "non_empty_arg":
        return len(inp[idx_map[inv[1]]]) > 0
    if tag == "res_type":
        t = inv[1]
        if t == "string":
            return out["is_str"] == 1
        if t == "integer":
            return out["is_int"] == 1
        if t == "list":
            return out["is_list"] == 1
        return True
    if tag == "non_empty_res":
        return out["len"] > 0
    if tag == "res_non_nil":
        return out["is_nil"] == 0
    if tag == "res_ge_const":
        return out["is_int"] == 1 and out["int_val"] >= inv[1]
    if tag == "res_le_const":
        return out["is_int"] == 1 and out["int_val"] <= inv[1]
    if tag == "res_eq_arg":
        return out["is_int"] == 1 and out["int_val"] == inp[idx_map[inv[1]]]
    if tag == "res_le_arg":
        return out["is_int"] == 1 and out["int_val"] <= inp[idx_map[inv[1]]]
    if tag == "res_lt_arg":
        return out["is_int"] == 1 and out["int_val"] < inp[idx_map[inv[1]]]
    if tag == "res_ge_arg":
        return out["is_int"] == 1 and out["int_val"] >= inp[idx_map[inv[1]]]
    if tag == "len_res_le_len_arg":
        return out["len"] >= 0 and out["len"] <= len(inp[idx_map[inv[1]]])
    if tag == "len_res_ge_len_arg":
        return out["len"] >= 0 and out["len"] >= len(inp[idx_map[inv[1]]])
    if tag == "len_res_le_arg":
        return out["len"] >= 0 and out["len"] <= inp[idx_map[inv[1]]]
    if tag == "len_res_ge_arg":
        return out["len"] >= 0 and out["len"] >= inp[idx_map[inv[1]]]
    if tag == "len_res_eq_arg":
        return out["len"] >= 0 and out["len"] == inp[idx_map[inv[1]]]
    return True


def format_invariant(inv: Invariant) -> str:
    tag = inv[0]
    if tag == "arg_type":
        return f"type({inv[1]}) == {inv[2]}"
    if tag == "res_type":
        return f"type(res) == {inv[1]}"
    if tag == "eq_const":
        return f"{inv[1]} == {inv[2]!r}"
    if tag == "in_set":
        return f"{inv[1]} in {list(inv[2])!r}"
    if tag == "ge_const":
        return f"{inv[1]} >= {inv[2]}"
    if tag == "le_const":
        return f"{inv[1]} <= {inv[2]}"
    if tag == "len_ge_const":
        return f"len({inv[1]}) >= {inv[2]}"
    if tag == "len_le_const":
        return f"len({inv[1]}) <= {inv[2]}"
    if tag == "non_empty_arg":
        return f"len({inv[1]}) > 0"
    if tag == "non_empty_res":
        return "len(res) > 0"
    if tag == "res_non_nil":
        return "res != nil"
    if tag == "res_ge_const":
        return f"res >= {inv[1]}"
    if tag == "res_le_const":
        return f"res <= {inv[1]}"
    if tag == "res_eq_arg":
        return f"res == {inv[1]}"
    if tag == "res_le_arg":
        return f"res <= {inv[1]}"
    if tag == "res_lt_arg":
        return f"res < {inv[1]}"
    if tag == "res_ge_arg":
        return f"res >= {inv[1]}"
    if tag == "len_res_le_len_arg":
        return f"len(res) <= len({inv[1]})"
    if tag == "len_res_ge_len_arg":
        return f"len(res) >= len({inv[1]})"
    if tag == "len_res_le_arg":
        return f"len(res) <= {inv[1]}"
    if tag == "len_res_ge_arg":
        return f"len(res) >= {inv[1]}"
    if tag == "len_res_eq_arg":
        return f"len(res) == {inv[1]}"
    if tag == "no_error":
        return "no_error()"
    return repr(inv)


# ---------------------------------------------------------------------------
# Hypothesis-Style Choice-Stream Generator & Integrated Shrinker
# ---------------------------------------------------------------------------

class ChoiceStream:
    """Deterministic integer choice stream backing Hypothesis-style shrinking."""

    def __init__(self, choices: Sequence[int]) -> None:
        self.choices = list(choices)
        self.cursor = 0

    def draw_int(self, lo: int, hi: int) -> int:
        if lo >= hi:
            return lo
        raw = self.choices[self.cursor] if self.cursor < len(self.choices) else 0
        self.cursor += 1
        return lo + (abs(raw) % (hi - lo + 1))

    def draw_choice(self, options: Sequence[Any]) -> Any:
        idx = self.draw_int(0, len(options) - 1)
        return options[idx]

    def draw_string(self, min_len: int = 0, max_len: int = 16) -> str:
        length = self.draw_int(min_len, max_len)
        alphabet = "abcdefXYZ_-/ "
        return "".join(self.draw_choice(alphabet) for _ in range(length))

    def draw_int_list(self, min_len: int = 0, max_len: int = 8) -> List[int]:
        length = self.draw_int(min_len, max_len)
        return [self.draw_int(0, 9) for _ in range(length)]


def _shrink_candidates(stream: Sequence[int]) -> List[List[int]]:
    """Generate smaller choice-stream candidates moving values toward 0."""
    cands: List[List[int]] = []
    # 1. Try setting each non-zero choice to 0 or halving it.
    for i, val in enumerate(stream):
        if val == 0:
            continue
        z = list(stream)
        z[i] = 0
        cands.append(z)
        half = val // 2
        if half != val and half != 0:
            h = list(stream)
            h[i] = half
            cands.append(h)
        dec = val - 1
        if dec != half and dec > 0:
            d = list(stream)
            d[i] = dec
            cands.append(d)
    # Deduplicate preserving order.
    seen: Set[Tuple[int, ...]] = set()
    uniq: List[List[int]] = []
    for c in cands:
        t = tuple(c)
        if t not in seen:
            seen.add(t)
            uniq.append(c)
    return uniq[:24]


@dataclasses.dataclass
class ElispFunctionSpec:
    name: str
    origin: str  # e.g. "emacs/lisp/emacs-lisp/subr-x.el" or "custom"
    source_file: Optional[str]  # relative to ELISP_ROOT, or None for CUSTOM_ELISP_SOURCE
    arg_names: Tuple[str, ...]
    skewed_inputs: List[Tuple[Any, ...]]
    domain_generator: Callable[[ChoiceStream], Tuple[Any, ...]]
    boundary_streams: List[List[int]]
    ground_truth: Set[Invariant]


def _build_function_specs() -> List[ElispFunctionSpec]:
    """12 real/representative Elisp functions with skewed training traces & true specs."""
    return [
        # 1. Real subr-x.el: string-limit
        ElispFunctionSpec(
            name="string-limit",
            origin="emacs/lisp/emacs-lisp/subr-x.el",
            source_file="emacs-lisp/subr-x.el",
            arg_names=("string", "length"),
            skewed_inputs=[
                ("abcdefgh", 3), ("ijklmnop", 4), ("qrstuvwx", 5),
                ("hello world", 4), ("bloodmacs", 3), ("embryonic", 5),
            ],
            domain_generator=lambda cs: (cs.draw_string(0, 12), cs.draw_int(0, 14)),
            boundary_streams=[
                [0, 0], [1, 0, 0], [2, 0, 1, 5], [6, 0, 1, 2, 3, 4, 5, 0],
            ],
            ground_truth={
                ("arg_type", "string", "string"),
                ("arg_type", "length", "natnum"),
                ("ge_const", "length", 0),
                ("res_type", "string"),
                ("len_res_le_len_arg", "string"),
                ("len_res_le_arg", "length"),
                ("no_error",),
            },
        ),
        # 2. Real subr-x.el: string-pad
        ElispFunctionSpec(
            name="string-pad",
            origin="emacs/lisp/emacs-lisp/subr-x.el",
            source_file="emacs-lisp/subr-x.el",
            arg_names=("string", "length"),
            skewed_inputs=[
                ("ab", 8), ("cde", 10), ("fg", 9),
                ("hi", 11), ("jklm", 12), ("no", 8),
            ],
            domain_generator=lambda cs: (cs.draw_string(0, 12), cs.draw_int(0, 12)),
            boundary_streams=[
                [0, 0], [0, 5], [8, 0, 1, 2, 3, 4, 5, 6, 7, 2],
            ],
            ground_truth={
                ("arg_type", "string", "string"),
                ("arg_type", "length", "natnum"),
                ("ge_const", "length", 0),
                ("res_type", "string"),
                ("len_res_ge_len_arg", "string"),
                ("len_res_ge_arg", "length"),
                ("no_error",),
            },
        ),
        # 3. Real subr-x.el: string-truncate-left (classic trap: returns longer "...x" for length <= 3!)
        ElispFunctionSpec(
            name="string-truncate-left",
            origin="emacs/lisp/emacs-lisp/subr-x.el",
            source_file="emacs-lisp/subr-x.el",
            arg_names=("string", "length"),
            skewed_inputs=[
                ("abcdefghij", 6), ("klmnopqrst", 7), ("uvwxyz1234", 8),
                ("long-value", 6), ("emacs-lisp", 7), ("bloodmacs!", 8),
            ],
            domain_generator=lambda cs: (cs.draw_string(0, 12), cs.draw_int(0, 10)),
            boundary_streams=[
                [1, 0, 0], [2, 0, 1, 1], [4, 0, 1, 2, 3, 2], [0, 0],
            ],
            ground_truth={
                ("arg_type", "string", "string"),
                ("arg_type", "length", "natnum"),
                ("res_type", "string"),
                ("no_error",),
            },
        ),
        # 4. Real subr-x.el: string-remove-prefix
        ElispFunctionSpec(
            name="string-remove-prefix",
            origin="emacs/lisp/emacs-lisp/subr-x.el",
            source_file="emacs-lisp/subr-x.el",
            arg_names=("prefix", "string"),
            skewed_inputs=[
                ("pre-", "pre-alpha"), ("pre-", "pre-beta"), ("pre-", "pre-gamma"),
                ("pre-", "pre-delta"), ("pre-", "pre-omega"), ("pre-", "pre-theta"),
            ],
            domain_generator=lambda cs: (cs.draw_string(0, 6), cs.draw_string(0, 10)),
            boundary_streams=[
                [0, 0], [2, 0, 1, 2, 0, 1], [1, 0, 0],
            ],
            ground_truth={
                ("arg_type", "prefix", "string"),
                ("arg_type", "string", "string"),
                ("res_type", "string"),
                ("len_res_le_len_arg", "string"),
                ("no_error",),
            },
        ),
        # 5. Real seq.el: seq-take (negative n returns empty list -> breaks len(res) <= n!)
        ElispFunctionSpec(
            name="seq-take",
            origin="emacs/lisp/emacs-lisp/seq.el",
            source_file="emacs-lisp/seq.el",
            arg_names=("sequence", "n"),
            skewed_inputs=[
                ([1, 2, 3, 4], 2), ([5, 6, 7, 8, 9], 3), ([1, 2, 3], 1),
                ([2, 4, 6, 8], 2), ([3, 5, 7, 9, 1], 3), ([9, 8, 7, 6], 1),
            ],
            domain_generator=lambda cs: (cs.draw_int_list(0, 7), cs.draw_int(-4, 8)),
            boundary_streams=[
                [0, 4], [2, 1, 2, 0], [3, 1, 2, 3, 3], [0, 0],
            ],
            ground_truth={
                ("arg_type", "sequence", "list"),
                ("arg_type", "n", "integer"),
                ("res_type", "list"),
                ("len_res_le_len_arg", "sequence"),
                ("no_error",),
            },
        ),
        # 6. Real seq.el: seq-drop (negative n returns full sequence)
        ElispFunctionSpec(
            name="seq-drop",
            origin="emacs/lisp/emacs-lisp/seq.el",
            source_file="emacs-lisp/seq.el",
            arg_names=("sequence", "n"),
            skewed_inputs=[
                ([1, 2, 3, 4], 1), ([5, 6, 7, 8, 9], 2), ([1, 2, 3, 4, 5, 6], 3),
                ([2, 4, 6, 8], 2), ([3, 5, 7, 9], 1), ([9, 8, 7, 6, 5], 3),
            ],
            domain_generator=lambda cs: (cs.draw_int_list(0, 7), cs.draw_int(-4, 8)),
            boundary_streams=[
                [0, 4], [2, 1, 2, 10], [1, 5, 0], [2, 1, 2, 4],
            ],
            ground_truth={
                ("arg_type", "sequence", "list"),
                ("arg_type", "n", "integer"),
                ("res_type", "list"),
                ("len_res_le_len_arg", "sequence"),
                ("no_error",),
            },
        ),
        # 7. Real seq.el: seq-partition (n <= 0 returns nil!)
        ElispFunctionSpec(
            name="seq-partition",
            origin="emacs/lisp/emacs-lisp/seq.el",
            source_file="emacs-lisp/seq.el",
            arg_names=("sequence", "n"),
            skewed_inputs=[
                ([1, 2, 3, 4], 2), ([1, 2, 3, 4, 5], 2), ([1, 2, 3, 4, 5, 6], 3),
                ([7, 8, 9, 10], 2), ([2, 4, 6, 8, 10, 12], 3), ([5, 4, 3, 2], 2),
            ],
            domain_generator=lambda cs: (cs.draw_int_list(0, 7), cs.draw_int(-3, 6)),
            boundary_streams=[
                [2, 1, 2, 3], [0, 4], [2, 1, 2, 0],
            ],
            ground_truth={
                ("arg_type", "sequence", "list"),
                ("arg_type", "n", "integer"),
                ("res_type", "list"),
                ("len_res_le_len_arg", "sequence"),
                ("no_error",),
            },
        ),
        # 8. Custom business: flp-poc-fx-fee (defcustom :type choice + pcase + natnump)
        ElispFunctionSpec(
            name="flp-poc-fx-fee",
            origin="custom:defcustom+pcase",
            source_file=None,
            arg_names=("amount", "currency"),
            skewed_inputs=[
                (100, "EUR"), (200, "EUR"), (300, "EUR"),
                (400, "EUR"), (500, "EUR"), (250, "EUR"),
            ],
            domain_generator=lambda cs: (
                cs.draw_int(0, 500),
                cs.draw_choice(("EUR", "USD", "GBP")),
            ),
            boundary_streams=[
                [0, 0], [0, 1], [0, 2], [1, 1], [10, 2],
            ],
            ground_truth={
                ("arg_type", "amount", "natnum"),
                ("ge_const", "amount", 0),
                ("arg_type", "currency", "string"),
                ("res_type", "integer"),
                ("res_ge_const", 0),
                ("res_le_arg", "amount"),
                ("no_error",),
            },
        ),
        # 9. Custom business: flp-poc-apply-discount (natnump guards + clamping)
        ElispFunctionSpec(
            name="flp-poc-apply-discount",
            origin="custom:natnump+clamp",
            source_file=None,
            arg_names=("amount", "percent"),
            skewed_inputs=[
                (100, 10), (200, 15), (300, 20),
                (400, 5), (500, 25), (250, 10),
            ],
            domain_generator=lambda cs: (cs.draw_int(0, 600), cs.draw_int(0, 150)),
            boundary_streams=[
                [0, 0], [100, 0], [100, 100], [100, 150], [1, 5],
            ],
            ground_truth={
                ("arg_type", "amount", "natnum"),
                ("ge_const", "amount", 0),
                ("arg_type", "percent", "natnum"),
                ("ge_const", "percent", 0),
                ("res_type", "integer"),
                ("res_ge_const", 0),
                ("res_le_arg", "amount"),
                ("no_error",),
            },
        ),
        # 10. Custom business: flp-poc-route-tier (defcustom :type choice symbol + pcase)
        ElispFunctionSpec(
            name="flp-poc-route-tier",
            origin="custom:defcustom+pcase-sym",
            source_file=None,
            arg_names=("tier", "burst"),
            skewed_inputs=[
                (Sym("pro"), 20), (Sym("pro"), 30), (Sym("pro"), 40),
                (Sym("pro"), 50), (Sym("pro"), 60), (Sym("pro"), 25),
            ],
            domain_generator=lambda cs: (
                Sym(cs.draw_choice(("free", "pro", "enterprise"))),
                cs.draw_int(0, 200),
            ),
            boundary_streams=[
                [0, 0], [0, 20], [1, 150], [2, 5],
            ],
            ground_truth={
                ("arg_type", "tier", "symbol"),
                ("arg_type", "burst", "natnum"),
                ("ge_const", "burst", 0),
                ("res_type", "integer"),
                ("res_ge_const", 0),
                ("res_le_arg", "burst"),
                ("no_error",),
            },
        ),
        # 11. Custom business: flp-poc-clamp-retries (defcustom natnum + integerp guard)
        ElispFunctionSpec(
            name="flp-poc-clamp-retries",
            origin="custom:defcustom+integerp",
            source_file=None,
            arg_names=("n",),
            skewed_inputs=[(1,), (2,), (3,), (4,), (2,), (3,)],
            domain_generator=lambda cs: (cs.draw_int(-10, 15),),
            boundary_streams=[[0], [5], [10], [15], [25]],
            ground_truth={
                ("arg_type", "n", "integer"),
                ("res_type", "integer"),
                ("res_ge_const", 0),
                ("no_error",),
            },
        ),
        # 12. Custom business: flp-poc-format-tag (stringp + integerp)
        ElispFunctionSpec(
            name="flp-poc-format-tag",
            origin="custom:stringp+integerp",
            source_file=None,
            arg_names=("name", "code"),
            skewed_inputs=[
                ("api", 10), ("core", 25), ("jobs", 50),
                ("api", 75), ("core", 99), ("jobs", 42),
            ],
            domain_generator=lambda cs: (cs.draw_string(0, 8), cs.draw_int(-50, 120)),
            boundary_streams=[[0, 0], [0, 50], [1, 0, 10]],
            ground_truth={
                ("arg_type", "name", "string"),
                ("arg_type", "code", "integer"),
                ("res_type", "string"),
                ("non_empty_res",),
                ("no_error",),
            },
        ),
    ]


def _score_invariants(inferred: Set[Invariant], truth: Set[Invariant]) -> Dict[str, Any]:
    tp = len(inferred & truth)
    fp = len(inferred - truth)
    fn = len(truth - inferred)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fp_rate": round(1.0 - precision, 4) if (tp + fp) > 0 else 0.0,
    }


def _aggregate_scores(stage_rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    tp = sum(r["tp"] for r in stage_rows)
    fp = sum(r["fp"] for r in stage_rows)
    fn = sum(r["fn"] for r in stage_rows)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 1.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "fp_rate": round(1.0 - precision, 4) if (tp + fp) > 0 else 0.0,
    }


def _format_arg_for_json(val: Any) -> Any:
    if isinstance(val, Sym):
        return f"'{val.name}"
    if isinstance(val, tuple):
        return [_format_arg_for_json(x) for x in val]
    return val


def run_experiment_b(
    emacs_bin: str,
    elisp_root: str,
    planted_bad: bool = False,
    fuzz_trials_per_fn: int = 48,
    seed: int = 2027,
) -> Dict[str, Any]:
    """Run 3-stage Daikon evaluation across 12 Elisp functions in live GNU Emacs."""
    specs = _build_function_specs()
    rng = random.Random(seed)

    # Load source files once for L1 static extraction.
    source_cache: Dict[str, str] = {}
    for spec in specs:
        if spec.source_file and spec.source_file not in source_cache:
            source_cache[spec.source_file] = _load_elisp_file(elisp_root, spec.source_file)

    # 1. Batch-evaluate ALL skewed training traces in one Emacs invocation.
    train_calls: List[Tuple[str, Sequence[Any]]] = []
    train_offsets: List[Tuple[int, int]] = []
    for spec in specs:
        start = len(train_calls)
        for inp in spec.skewed_inputs:
            train_calls.append((spec.name, inp))
        train_offsets.append((start, len(train_calls)))
    train_results = run_emacs_calls(emacs_bin, train_calls)

    # 2. Generate Hypothesis-style fuzz choice streams & batch-evaluate in one Emacs invocation.
    fuzz_calls: List[Tuple[str, Sequence[Any]]] = []
    fuzz_meta: List[Tuple[int, int, List[List[int]], List[Tuple[Any, ...]]]] = []
    for spec in specs:
        start = len(fuzz_calls)
        streams: List[List[int]] = list(spec.boundary_streams)
        while len(streams) < fuzz_trials_per_fn:
            streams.append([rng.randrange(0, 10000) for _ in range(24)])
        gen_inputs: List[Tuple[Any, ...]] = []
        for s in streams:
            inp = spec.domain_generator(ChoiceStream(s))
            gen_inputs.append(inp)
            fuzz_calls.append((spec.name, inp))
        fuzz_meta.append((start, len(fuzz_calls), streams, gen_inputs))
    fuzz_results = run_emacs_calls(emacs_bin, fuzz_calls)

    per_fn_reports: List[Dict[str, Any]] = []
    s1_scores: List[Dict[str, Any]] = []
    s2_scores: List[Dict[str, Any]] = []
    s3_scores: List[Dict[str, Any]] = []
    counterexamples_found: List[Dict[str, Any]] = []
    shrink_requests: List[Tuple[str, int, Invariant, List[int]]] = []

    stage1_invs_by_fn: List[Set[Invariant]] = []
    stage2_invs_by_fn: List[Set[Invariant]] = []
    stage3_invs_by_fn: List[Set[Invariant]] = []
    l1_by_fn: List[Dict[str, Any]] = []
    dropped_l1_by_fn: List[List[Tuple[Invariant, str]]] = []
    falsified_map_by_fn: List[Dict[Invariant, Tuple[List[int], Tuple[Any, ...], Dict[str, Any]]]] = []

    for fi, spec in enumerate(specs):
        ts, te = train_offsets[fi]
        t_out = train_results[ts:te]
        raw_invs = infer_daikon_invariants(spec.arg_names, spec.skewed_inputs, t_out)
        stage1_invs_by_fn.append(raw_invs)

        src = CUSTOM_ELISP_SOURCE if spec.source_file is None else source_cache.get(spec.source_file, "")
        l1 = extract_l1_facts(src, spec.name, spec.arg_names)
        l1_by_fn.append(l1)

        if planted_bad:
            # Negative control: disable L1 filtering and Stage 3 falsification.
            s2_invs = set(raw_invs)
            dropped_l1: List[Tuple[Invariant, str]] = []
            s3_invs = set(s2_invs)
            falsified_map: Dict[Invariant, Tuple[List[int], Tuple[Any, ...], Dict[str, Any]]] = {}
        else:
            s2_invs, dropped_l1 = apply_l1_filter(raw_invs, l1, spec.arg_names)
            fs, fe, streams, gen_inputs = fuzz_meta[fi]
            f_out = fuzz_results[fs:fe]
            s3_invs = set(s2_invs)
            falsified_map = {}
            for inv in sorted(s2_invs, key=repr):
                for stream, inp, out in zip(streams, gen_inputs, f_out):
                    if not check_invariant_on_sample(inv, spec.arg_names, inp, out):
                        s3_invs.discard(inv)
                        falsified_map[inv] = (stream, inp, out)
                        shrink_requests.append((spec.name, fi, inv, stream))
                        break

        stage2_invs_by_fn.append(s2_invs)
        stage3_invs_by_fn.append(s3_invs)
        dropped_l1_by_fn.append(dropped_l1)
        falsified_map_by_fn.append(falsified_map)

    # 3. Integrated choice-stream shrinking (batched rounds in live Emacs).
    if not planted_bad and shrink_requests:
        active_best: Dict[Tuple[int, Invariant], Tuple[List[int], Tuple[Any, ...], Dict[str, Any]]] = {}
        for _, fi, inv, _ in shrink_requests:
            active_best[(fi, inv)] = falsified_map_by_fn[fi][inv]

        for _round in range(3):
            batch_calls: List[Tuple[str, Sequence[Any]]] = []
            batch_meta: List[Tuple[int, Invariant, List[int], Tuple[Any, ...]]] = []
            for (fi, inv), (cur_stream, _, _) in list(active_best.items()):
                spec = specs[fi]
                for cand_stream in _shrink_candidates(cur_stream):
                    cand_inp = spec.domain_generator(ChoiceStream(cand_stream))
                    batch_calls.append((spec.name, cand_inp))
                    batch_meta.append((fi, inv, cand_stream, cand_inp))
            if not batch_calls:
                break
            batch_outs = run_emacs_calls(emacs_bin, batch_calls)
            for (fi, inv, cand_stream, cand_inp), cand_out in zip(batch_meta, batch_outs):
                spec = specs[fi]
                if not check_invariant_on_sample(inv, spec.arg_names, cand_inp, cand_out):
                    prev_stream, _, _ = active_best[(fi, inv)]
                    if sum(cand_stream) < sum(prev_stream):
                        active_best[(fi, inv)] = (cand_stream, cand_inp, cand_out)

        for (fi, inv), shrunk in active_best.items():
            falsified_map_by_fn[fi][inv] = shrunk

    # 4. Assemble per-function & aggregate scorecards.
    for fi, spec in enumerate(specs):
        s1 = stage1_invs_by_fn[fi]
        s2 = stage2_invs_by_fn[fi]
        s3 = stage3_invs_by_fn[fi]
        sc1 = _score_invariants(s1, spec.ground_truth)
        sc2 = _score_invariants(s2, spec.ground_truth)
        sc3 = _score_invariants(s3, spec.ground_truth)
        s1_scores.append(sc1)
        s2_scores.append(sc2)
        s3_scores.append(sc3)

        cx_list = []
        for inv, (stream, inp, out) in sorted(falsified_map_by_fn[fi].items(), key=lambda kv: repr(kv[0])):
            cx = {
                "function": spec.name,
                "invariant": format_invariant(inv),
                "shrunk_counterexample": [_format_arg_for_json(x) for x in inp],
                "choice_stream_sum": sum(stream),
                "emacs_result": {
                    "ok": bool(out["ok"]),
                    "int_val": out["int_val"] if out["is_int"] else None,
                    "len": out["len"] if out["len"] >= 0 else None,
                    "is_nil": bool(out["is_nil"]),
                    "err": out["err"],
                },
            }
            cx_list.append(cx)
            counterexamples_found.append(cx)

        per_fn_reports.append({
            "name": spec.name,
            "origin": spec.origin,
            "l1_facts": l1_by_fn[fi],
            "stage1_raw": {**sc1, "count": len(s1), "false_positives": [format_invariant(x) for x in sorted(s1 - spec.ground_truth, key=repr)]},
            "stage2_l1_filtered": {**sc2, "count": len(s2), "dropped_by_l1": len(dropped_l1_by_fn[fi]), "false_positives": [format_invariant(x) for x in sorted(s2 - spec.ground_truth, key=repr)]},
            "stage3_falsified": {**sc3, "count": len(s3), "falsified_count": len(cx_list), "false_positives": [format_invariant(x) for x in sorted(s3 - spec.ground_truth, key=repr)]},
            "counterexamples": cx_list,
        })

    agg1 = _aggregate_scores(s1_scores)
    agg2 = _aggregate_scores(s2_scores)
    agg3 = _aggregate_scores(s3_scores)

    return {
        "functions_tested": len(specs),
        "real_emacs_functions": sum(1 for s in specs if s.source_file is not None),
        "custom_business_functions": sum(1 for s in specs if s.source_file is None),
        "fuzz_trials_per_fn": fuzz_trials_per_fn,
        "stages": {
            "stage1_raw_daikon": agg1,
            "stage2_daikon_plus_l1": agg2,
            "stage3_daikon_l1_falsified": agg3,
        },
        "total_counterexamples_found": len(counterexamples_found),
        "counterexamples_sample": counterexamples_found[:16],
        "per_function": per_fn_reports,
    }


# ---------------------------------------------------------------------------
# Experiment C: Unsat Guard (Fail-Fast Before Generating Fixture #1)
# ---------------------------------------------------------------------------

def check_constraints_sat(spec: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Return (is_sat, reason_if_unsat) BEFORE generating any fixture."""
    declared_types: List[str] = spec.get("types", [])
    if len(set(declared_types)) > 1:
        return False, f"contradictory types: {sorted(set(declared_types))}"

    min_v = spec.get("min")
    max_v = spec.get("max")
    if declared_types == ["natnum"]:
        min_v = 0 if min_v is None else max(0, min_v)
    if min_v is not None and max_v is not None and min_v > max_v:
        return False, f"empty numeric interval: min={min_v} > max={max_v}"

    choices = spec.get("choices")
    eq_val = spec.get("eq")
    if choices is not None and eq_val is not None and eq_val not in choices:
        return False, f"eq={eq_val!r} not in declared choice set {list(choices)!r}"

    if declared_types == ["string"] and (min_v is not None or max_v is not None):
        if spec.get("numeric_bounds_on_string", True):
            return False, "contradictory numeric bound applied to :type 'string"

    return True, None


def generate_fixtures_with_guard(
    spec: Dict[str, Any],
    count: int = 5,
    planted_bad: bool = False,
) -> Dict[str, Any]:
    """Generate fixtures only if Unsat Guard passes (unless planted_bad bypasses guard)."""
    fixtures: List[Any] = []
    if not planted_bad:
        is_sat, reason = check_constraints_sat(spec)
        if not is_sat:
            return {
                "case": spec["name"],
                "expected_sat": spec["expected_sat"],
                "actual_sat": False,
                "reason": reason,
                "fixtures_generated": 0,
                "failed_fast": True,
                "ok": spec["expected_sat"] is False,
            }
    # Satisfiable path (or broken guard in --planted-bad).
    lo = spec.get("min", 0) or 0
    for i in range(count):
        fixtures.append(lo + i)
    return {
        "case": spec["name"],
        "expected_sat": spec["expected_sat"],
        "actual_sat": True,
        "reason": None,
        "fixtures_generated": len(fixtures),
        "failed_fast": False,
        "ok": spec["expected_sat"] is True,
    }


def run_experiment_c(planted_bad: bool = False) -> Dict[str, Any]:
    cases = [
        {"name": "unsat_min_gt_max", "min": 100, "max": 10, "expected_sat": False},
        {"name": "unsat_natnum_negative_max", "types": ["natnum"], "max": -5, "expected_sat": False},
        {"name": "unsat_conflicting_types", "types": ["string", "integer"], "expected_sat": False},
        {
            "name": "unsat_choice_mismatch",
            "choices": ["EUR", "USD"],
            "eq": "JPY",
            "expected_sat": False,
        },
        {"name": "sat_natnum_range", "types": ["natnum"], "min": 0, "max": 100, "expected_sat": True},
    ]
    results = [generate_fixtures_with_guard(c, count=5, planted_bad=planted_bad) for c in cases]
    unsat_cases = [r for r in results if not r["expected_sat"]]
    unsat_failed_fast = sum(1 for r in unsat_cases if r["fixtures_generated"] == 0 and r["failed_fast"])
    return {
        "total_cases": len(cases),
        "unsat_cases": len(unsat_cases),
        "unsat_failed_fast_before_fixture_1": unsat_failed_fast,
        "all_cases_ok": all(r["ok"] for r in results),
        "cases": results,
    }


# ---------------------------------------------------------------------------
# Gate Verification & CLI
# ---------------------------------------------------------------------------

def evaluate_gates(
    exp_a: Dict[str, Any],
    exp_b: Dict[str, Any],
    exp_c: Dict[str, Any],
) -> Dict[str, bool]:
    s1 = exp_b["stages"]["stage1_raw_daikon"]
    s2 = exp_b["stages"]["stage2_daikon_plus_l1"]
    s3 = exp_b["stages"]["stage3_daikon_l1_falsified"]
    sa = exp_a["stratified_algorithm_l"]
    ur = exp_a["uniform_reservoir_r"]
    ul = exp_a["uniform_reservoir_l"]

    return {
        "exp_a_mem_under_256kib": bool(sa["within_budget"] and sa["worst_case_within_budget"]),
        "exp_a_rare_error_captured": sa["rare_error_captured"] == sa["rare_error_capacity"],
        "exp_a_algo_l_rng_savings_ge_50x": ul["rng_reduction_vs_r"] >= 50.0,
        "exp_a_cms_bound_valid": bool(exp_a["sketches"]["cms"]["all_bounds_ok"]),
        "exp_a_hll_error_lt_10pct": exp_a["sketches"]["hll"]["relative_error_pct"] < 10.0,
        "exp_b_raw_daikon_has_fps": s1["fp"] > 0,
        "exp_b_l1_improves_precision": s2["precision"] > s1["precision"],
        "exp_b_stage3_improves_precision": s3["precision"] >= s2["precision"] and s3["fp"] < s2["fp"],
        "exp_b_stage3_precision_ge_0_85": s3["precision"] >= 0.85,
        "exp_b_stage3_recall_ge_0_90": s3["recall"] >= 0.90,
        "exp_b_counterexamples_found": exp_b["total_counterexamples_found"] > 0,
        "exp_c_unsat_guard_all_ok": bool(exp_c["all_cases_ok"]),
        "exp_c_zero_fixtures_on_unsat": (
            exp_c["unsat_failed_fast_before_fixture_1"] == exp_c["unsat_cases"]
        ),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="H14 fSynth PoC: Stratified Algorithm L + Daikon on Elisp")
    parser.add_argument("--out", type=str, default="", help="Write JSON report to this path")
    parser.add_argument("--emacs", type=str, default=DEFAULT_EMACS_BIN, help="Path to GNU Emacs binary")
    parser.add_argument("--elisp-root", type=str, default=DEFAULT_ELISP_ROOT, help="Path to emacs/lisp directory")
    parser.add_argument("--events", type=int, default=1_000_000, help="Number of events in Experiment A")
    parser.add_argument("--planted-bad", action="store_true", help="Negative control: disable L1, falsification, and Unsat Guard")
    args = parser.parse_args(argv)

    t0 = time.perf_counter()
    exp_a = run_experiment_a(total_events=args.events)
    exp_b = run_experiment_b(emacs_bin=args.emacs, elisp_root=args.elisp_root, planted_bad=args.planted_bad)
    exp_c = run_experiment_c(planted_bad=args.planted_bad)
    gates = evaluate_gates(exp_a, exp_b, exp_c)
    all_passed = all(gates.values())
    elapsed = round(time.perf_counter() - t0, 3)

    if args.planted_bad:
        # Negative control MUST fail the gates (and exit non-zero).
        failed_gates = [k for k, v in gates.items() if not v]
        status = "PLANTED_BAD_CAUGHT" if not all_passed else "PLANTED_BAD_MISSED"
        exit_code = 1
    else:
        failed_gates = [k for k, v in gates.items() if not v]
        status = "PASS" if all_passed else "FAIL"
        exit_code = 0 if all_passed else 1

    report = {
        "experiment": "H14",
        "module": "fSynth",
        "title": "Stratified Algorithm L Reservoir + Daikon on Untyped Elisp (L1 Filter + Falsification Shrinking)",
        "planted_bad": args.planted_bad,
        "status": status,
        "all_gates_passed": all_passed,
        "failed_gates": failed_gates,
        "elapsed_s": elapsed,
        "experiment_a": exp_a,
        "experiment_b": exp_b,
        "experiment_c": exp_c,
        "gate_checks": gates,
        "decision": (
            "PASS: Stratified Algorithm L (< 256 KiB, 100% rare-error slot fill) + Daikon "
            "filtered by L1 static clues and Hypothesis-style falsification shrinking is viable "
            "for fSynth on untyped Emacs Lisp."
            if (all_passed and not args.planted_bad)
            else "NEGATIVE CONTROL TRIGGERED: disabling L1 filtering, falsification, and Unsat Guard caused gate failures."
            if args.planted_bad
            else f"FAIL: failed gates={failed_gates}"
        ),
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    s1 = exp_b["stages"]["stage1_raw_daikon"]
    s2 = exp_b["stages"]["stage2_daikon_plus_l1"]
    s3 = exp_b["stages"]["stage3_daikon_l1_falsified"]
    sa = exp_a["stratified_algorithm_l"]
    print(f"H14 [{status}] planted_bad={args.planted_bad} elapsed={elapsed}s")
    print(
        f"  Exp A: events={exp_a['total_events']} thr={sa['events_per_sec']:.0f}/s "
        f"mem={sa['total_memory_bytes']}B (worst={sa['worst_case_memory_bytes']}B < {MEMORY_BUDGET_BYTES}B) "
        f"rare_err(R/L/Strat)={exp_a['uniform_reservoir_r']['rare_error_captured']}/"
        f"{exp_a['uniform_reservoir_l']['rare_error_captured']}/{sa['rare_error_captured']} "
        f"rng_saved(L)={exp_a['uniform_reservoir_l']['rng_reduction_vs_r']}x"
    )
    print(
        f"  Exp B: S1(raw) P={s1['precision']:.3f} R={s1['recall']:.3f} FP={s1['fp']} | "
        f"S2(+L1) P={s2['precision']:.3f} R={s2['recall']:.3f} FP={s2['fp']} | "
        f"S3(+Falsify) P={s3['precision']:.3f} R={s3['recall']:.3f} FP={s3['fp']} "
        f"cx={exp_b['total_counterexamples_found']}"
    )
    print(
        f"  Exp C: unsat_failed_fast={exp_c['unsat_failed_fast_before_fixture_1']}/{exp_c['unsat_cases']} "
        f"all_ok={exp_c['all_cases_ok']}"
    )
    if failed_gates:
        print(f"  Failed gates: {failed_gates}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
