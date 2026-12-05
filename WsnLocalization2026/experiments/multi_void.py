"""Supplemental obstacle layouts for the greedy-routing stress test.

Each layout is generated independently from the same placement and routing
code used by routing_voids.py. The supplemental manuscript protocol is
N=250, seeds 0–4, and 100 connected pairs per seed (hop distance at least 3).
Pair draws use the same generator family as the original void campaign
(numpy Generator seed 40000 + topology seed).

Layouts
-------
central        original central rectangle (available, not the Table 10 cohort)
central_wide   wider central rectangle
left_offset    original-sized rectangle shifted left
two_voids      two separated vertical rectangles

These layouts do not establish a general recovery guarantee.

Outputs
-------
Results/routing_multivoid_raw.csv
Results/routing_multivoid_per_seed.csv
Results/routing_multivoid_summary.csv

  python experiments/multi_void.py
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

from _routing_common import RESULTS, ensure_dirs, route_cases, sample_pairs  # noqa: E402
from src.greedy_directional_routing import hop_distance_matrix  # noqa: E402
from src.metrics import routing_metrics  # noqa: E402
from src.relative_localization import (  # noqa: E402
    build_layout,
    embed_relative_map,
    obstacle_layout_catalog,
)

SUPPLEMENTAL_LAYOUTS = ("central_wide", "left_offset", "two_voids")
DISPLAY = {
    "central": "Central",
    "central_wide": "Central-wide",
    "left_offset": "Left-offset",
    "two_voids": "Two voids",
}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Multi-void greedy routing comparison.")
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--pairs", type=int, default=100)
    p.add_argument("--n", type=int, default=250)
    p.add_argument("--k", type=int, default=10)
    p.add_argument(
        "--layouts",
        nargs="+",
        default=list(SUPPLEMENTAL_LAYOUTS),
        help="Layout names from obstacle_layout_catalog.",
    )
    p.add_argument(
        "--quick",
        action="store_true",
        help="One seed, 10 pairs, central_wide only. Writes under Results/quick.",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    ensure_dirs()
    catalog = obstacle_layout_catalog()
    layouts = ["central_wide"] if args.quick else list(args.layouts)
    unknown = [name for name in layouts if name not in catalog]
    if unknown:
        raise SystemExit(f"Unknown layouts {unknown}. Known: {sorted(catalog)}")
    n_seeds = 1 if args.quick else args.seeds
    n_pairs = 10 if args.quick else args.pairs
    out_dir = RESULTS / "quick" if args.quick else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)

    per_seed = []
    raw_rows = []
    print(
        f"Multi-void routing: N={args.n}, seeds=0..{n_seeds - 1}, "
        f"pairs={n_pairs}, layouts={layouts}"
    )
    for layout_name in layouts:
        obstacles = catalog[layout_name]
        for seed in range(n_seeds):
            layout = build_layout(
                n_nodes=args.n,
                seed=seed,
                k_neighbors=args.k,
                obstacles=obstacles,
                range_factor=2.8,
            )
            layout = embed_relative_map(layout, seed=seed)
            hop_dist = hop_distance_matrix(layout.radio_ids, layout.n_nodes)
            rng = np.random.default_rng(40_000 + seed)
            pairs = sample_pairs(
                layout.n_nodes, n_pairs, rng, hop_dist, min_hops=3
            )
            routes = route_cases(layout, pairs, hop_dist)
            line = [
                f"{layout_name} seed={seed:02d} connected={int(layout.connected)} "
                f"pairs={len(pairs)}"
            ]
            for name, routed in routes.items():
                metrics = routing_metrics(routed)
                per_seed.append(
                    {
                        "layout": layout_name,
                        "layout_label": DISPLAY.get(layout_name, layout_name),
                        "n_nodes": args.n,
                        "seed": seed,
                        "connected": int(layout.connected),
                        "n_obstacles": len(obstacles),
                        "case": name,
                        **metrics,
                    }
                )
                for route in routed:
                    raw_rows.append(
                        {
                            "layout": layout_name,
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
                line.append(f"{name[0]} PDR={metrics['pdr']:.3f}")
            print("  " + "  ".join(line))

    per = pd.DataFrame(per_seed)
    raw = pd.DataFrame(raw_rows)
    summary = (
        per.groupby(["layout", "layout_label", "case"], as_index=False)
        .agg(
            n_seeds=("seed", "nunique"),
            n_pairs=("n_pairs", "sum"),
            connected_rate=("connected", "mean"),
            pdr=("pdr", "mean"),
            pdr_std=("pdr", "std"),
            mean_hops_delivered=("mean_hops_delivered", "mean"),
            mean_stretch_delivered=("mean_stretch_delivered", "mean"),
            greedy_failure_rate=("greedy_failure_rate", "mean"),
            loop_rate=("loop_rate", "mean"),
            dead_end_rate=("dead_end_rate", "mean"),
            hop_limit_rate=("hop_limit_rate", "mean"),
            decision_agreement=("decision_agreement", "mean"),
        )
        .sort_values(["layout", "case"])
    )
    raw_path = out_dir / "routing_multivoid_raw.csv"
    per_path = out_dir / "routing_multivoid_per_seed.csv"
    sum_path = out_dir / "routing_multivoid_summary.csv"
    raw.to_csv(raw_path, index=False)
    per.to_csv(per_path, index=False)
    summary.to_csv(sum_path, index=False)
    print("\nSummary:")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(
        "\nThese means describe the tested rectangles only. "
        "They are not a general recovery guarantee."
    )
    print("Wrote:")
    for path in (raw_path, per_path, sum_path):
        print(" ", path)


if __name__ == "__main__":
    main()
