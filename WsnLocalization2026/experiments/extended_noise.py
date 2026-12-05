"""Supplemental coordinate-perturbation campaign beyond the primary 0–30% study.

The primary levels stay in localization_noise_sensitivity.py and are not
overwritten. This script repeats the same placement, map, pair generator and
noise generator at 0, 40, 50, 75 and 100 percent of nominal spacing.

Acceptance is fixed before the numbers are interpreted:

    PDR >= 0.99
    and mean hop stretch <= 1.05 times the supplemental zero-noise mean stretch.

Manuscript protocol: N=250, seeds 0–4, 200 connected pairs per seed.

Outputs
-------
Results/routing_noise_extended_raw.csv
Results/routing_noise_extended_summary.csv
Results/routing_noise_extended_acceptance.csv

  python experiments/extended_noise.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from _routing_common import RESULTS, ensure_dirs, prepared_layout, sample_pairs  # noqa: E402
from localization_noise_sensitivity import NOISE_LEVELS  # noqa: E402
from src.greedy_directional_routing import greedy_route, hop_distance_matrix  # noqa: E402
from src.metrics import routing_metrics  # noqa: E402
from src.relative_localization import perturb_coords  # noqa: E402

# Includes 0% so the 5% stretch limit is computed on this supplemental cohort.
EXTENDED_LEVELS = (0.0, 0.40, 0.50, 0.75, 1.00)
PDR_MIN = 0.99
STRETCH_INFLATION = 1.05
PRIMARY_LEVELS = (0.0, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Supplemental high coordinate-noise routing.")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--pairs", type=int, default=200)
    p.add_argument("--n", type=int, default=250)
    p.add_argument("--k", type=int, default=10)
    p.add_argument(
        "--quick",
        action="store_true",
        help="One seed and 20 pairs. Writes under Results/quick.",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    if tuple(NOISE_LEVELS) != PRIMARY_LEVELS:
        raise RuntimeError(
            "Primary noise levels changed; the supplemental script expects "
            f"{PRIMARY_LEVELS}, found {tuple(NOISE_LEVELS)}."
        )
    ensure_dirs()
    n_seeds = 1 if args.quick else args.seeds
    n_pairs = 20 if args.quick else args.pairs
    out_dir = RESULTS / "quick" if args.quick else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    print(
        f"Extended noise: N={args.n}, seeds=0..{n_seeds - 1}, pairs={n_pairs}, "
        f"levels={list(EXTENDED_LEVELS)}"
    )
    for seed in range(n_seeds):
        layout = prepared_layout(args.n, seed, args.k)
        hop_dist = hop_distance_matrix(layout.radio_ids, layout.n_nodes)
        # Same pair stream as the primary noise script; fewer pairs is a prefix.
        rng_pairs = np.random.default_rng(20_000 + seed)
        pairs = sample_pairs(layout.n_nodes, n_pairs, rng_pairs, hop_dist)
        base = layout.relative
        for level in EXTENDED_LEVELS:
            rng = np.random.default_rng(30_000 + seed * 100 + int(level * 100))
            noisy = perturb_coords(base, level * layout.spacing, rng)
            routes = [
                greedy_route(s, d, noisy, layout.radio_ids, hop_dist=hop_dist)
                for s, d in pairs
            ]
            metrics = routing_metrics(routes)
            rows.append(
                {
                    "n_nodes": args.n,
                    "seed": seed,
                    "n_pairs_requested": n_pairs,
                    "noise_frac_spacing": level,
                    "sigma_px": level * layout.spacing,
                    "campaign": "supplemental",
                    **metrics,
                }
            )
            print(
                f"  seed={seed:02d} noise={100 * level:5.0f}%  "
                f"PDR={metrics['pdr']:.3f}  "
                f"stretch={metrics['mean_stretch_delivered']:.3f}"
            )

    raw = pd.DataFrame(rows)
    summary = (
        raw.groupby("noise_frac_spacing", as_index=False)
        .agg(
            n_seeds=("seed", "nunique"),
            n_pairs=("n_pairs", "sum"),
            pdr=("pdr", "mean"),
            pdr_std=("pdr", "std"),
            mean_stretch_delivered=("mean_stretch_delivered", "mean"),
            stretch_std=("mean_stretch_delivered", "std"),
            greedy_failure_rate=("greedy_failure_rate", "mean"),
            loop_rate=("loop_rate", "mean"),
            dead_end_rate=("dead_end_rate", "mean"),
        )
        .sort_values("noise_frac_spacing")
    )
    zero = summary.loc[summary["noise_frac_spacing"] == 0.0, "mean_stretch_delivered"]
    zero_stretch = float(zero.iloc[0]) if len(zero) else float("nan")
    stretch_limit = STRETCH_INFLATION * zero_stretch
    summary["zero_noise_mean_stretch"] = zero_stretch
    summary["stretch_limit"] = stretch_limit
    summary["pdr_acceptable"] = summary["pdr"] >= PDR_MIN
    summary["stretch_acceptable"] = summary["mean_stretch_delivered"] <= stretch_limit
    summary["accepted"] = summary["pdr_acceptable"] & summary["stretch_acceptable"]

    raw_path = out_dir / "routing_noise_extended_raw.csv"
    sum_path = out_dir / "routing_noise_extended_summary.csv"
    acc_path = out_dir / "routing_noise_extended_acceptance.csv"
    raw.to_csv(raw_path, index=False)
    summary.to_csv(sum_path, index=False)
    summary.to_csv(acc_path, index=False)
    print("\nSummary:")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(
        f"\nAcceptance: PDR>={PDR_MIN} and stretch<=1.05*zero-noise "
        f"({zero_stretch:.4f} -> limit {stretch_limit:.4f})."
    )
    print("Wrote:")
    for path in (raw_path, sum_path, acc_path):
        print(" ", path)


if __name__ == "__main__":
    main()
