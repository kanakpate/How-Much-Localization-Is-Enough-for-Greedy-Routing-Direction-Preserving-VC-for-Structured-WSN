"""Distance-progress and VCap-style baselines on the principal routing graphs.

Uses the same N=250 layouts and the same connected source-destination draws
as routing_reference_vs_relative.py (20 seeds, 500 pairs, Generator seed
10000 + topology seed).

Cases
-----
D  strict distance-progress greedy on reference coordinates
E  strict distance-progress greedy on MDS coordinates
F  VCap-style pure-greedy baseline (three farthest-point hop landmarks, L1)

Case F is not a reproduction of the original distributed VCap election.

Outputs
-------
Results/routing_baselines_raw.csv
Results/routing_baselines_per_seed.csv
Results/routing_baselines_summary.csv

  python experiments/routing_baselines.py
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
from src.greedy_directional_routing import (  # noqa: E402
    distance_progress_route,
    hop_distance_matrix,
    select_farthest_point_landmarks,
    vcap_style_greedy_route,
    virtual_hop_coordinates,
)
from src.metrics import routing_metrics  # noqa: E402

CASES = (
    ("D_reference_distance_progress", "reference"),
    ("E_mds_distance_progress", "mds"),
    ("F_vcap_style_pure_greedy", "vcap"),
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Distance-progress and VCap-style baselines.")
    p.add_argument("--seeds", type=int, default=20)
    p.add_argument("--pairs", type=int, default=500)
    p.add_argument("--n", type=int, default=250)
    p.add_argument("--k", type=int, default=10)
    p.add_argument(
        "--quick",
        action="store_true",
        help="One seed and 20 pairs. Writes under Results/quick.",
    )
    return p.parse_args()


def route_seed(n: int, seed: int, k: int, n_pairs: int):
    layout = prepared_layout(n, seed, k)
    hop_dist = hop_distance_matrix(layout.radio_ids, layout.n_nodes)
    rng = np.random.default_rng(10_000 + seed)
    pairs = sample_pairs(layout.n_nodes, n_pairs, rng, hop_dist)
    landmarks = select_farthest_point_landmarks(hop_dist, n_landmarks=3)
    virtual = virtual_hop_coordinates(hop_dist, landmarks)
    routed = {
        "D_reference_distance_progress": [
            distance_progress_route(s, d, layout.reference, layout.radio_ids, hop_dist)
            for s, d in pairs
        ],
        "E_mds_distance_progress": [
            distance_progress_route(s, d, layout.mds, layout.radio_ids, hop_dist)
            for s, d in pairs
        ],
        "F_vcap_style_pure_greedy": [
            vcap_style_greedy_route(s, d, virtual, layout.radio_ids, hop_dist)
            for s, d in pairs
        ],
    }
    return layout, pairs, landmarks, routed


def main() -> None:
    args = parse_args()
    ensure_dirs()
    n_seeds = 1 if args.quick else args.seeds
    n_pairs = 20 if args.quick else args.pairs
    out_dir = RESULTS / "quick" if args.quick else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)
    per_rows = []
    raw_rows = []
    print(
        f"Routing baselines: N={args.n}, seeds=0..{n_seeds - 1}, pairs/seed={n_pairs}"
    )
    for seed in range(n_seeds):
        layout, pairs, landmarks, routed = route_seed(args.n, seed, args.k, n_pairs)
        line = [f"seed={seed:02d} landmarks={landmarks} pairs={len(pairs)}"]
        for name, routes in routed.items():
            metrics = routing_metrics(routes)
            per_rows.append(
                {
                    "n_nodes": args.n,
                    "seed": seed,
                    "k_neighbors": args.k,
                    "connected": int(layout.connected),
                    "n_pairs_requested": n_pairs,
                    "landmarks": ",".join(str(v) for v in landmarks),
                    "case": name,
                    **metrics,
                }
            )
            for route in routes:
                raw_rows.append(
                    {
                        "n_nodes": args.n,
                        "seed": seed,
                        "case": name,
                        "src": route.src,
                        "dest": route.dest,
                        "status": route.status,
                        "hop_count": route.hop_count,
                        "shortest_hops": route.shortest_hops,
                        "stretch": route.stretch,
                    }
                )
            line.append(
                f"{name[0]} PDR={metrics['pdr']:.3f} "
                f"stretch={metrics['mean_stretch_delivered']:.3f} "
                f"fail={metrics['greedy_failure_rate']:.3f}"
            )
        print("  " + "  ".join(line))

    per = pd.DataFrame(per_rows)
    raw = pd.DataFrame(raw_rows)
    summary = (
        per.groupby("case", as_index=False)
        .agg(
            n_seeds=("seed", "nunique"),
            n_pairs=("n_pairs", "sum"),
            pdr=("pdr", "mean"),
            pdr_std=("pdr", "std"),
            mean_hops_delivered=("mean_hops_delivered", "mean"),
            mean_stretch_delivered=("mean_stretch_delivered", "mean"),
            greedy_failure_rate=("greedy_failure_rate", "mean"),
            loop_rate=("loop_rate", "mean"),
            dead_end_rate=("dead_end_rate", "mean"),
            hop_limit_rate=("hop_limit_rate", "mean"),
            disconnected_rate=("disconnected_rate", "mean"),
        )
        .sort_values("case")
    )
    raw_path = out_dir / "routing_baselines_raw.csv"
    per_path = out_dir / "routing_baselines_per_seed.csv"
    sum_path = out_dir / "routing_baselines_summary.csv"
    raw.to_csv(raw_path, index=False)
    per.to_csv(per_path, index=False)
    summary.to_csv(sum_path, index=False)
    print("\nSummary:")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(
        "\nCase F is a VCap-style pure-greedy baseline with deterministic "
        "farthest-point landmarks, not the original distributed VCap implementation."
    )
    print("Wrote:")
    for path in (raw_path, per_path, sum_path):
        print(" ", path)


if __name__ == "__main__":
    main()
