"""N=250 residual trajectory of the one-sided refinement.

For each seed the classical MDS map is recorded at tick 0, then the same
asymmetric update used by the Table 6 ablation is applied for 150 ticks.
Checkpoints record the mean upper-bound violation, the number and fraction of
violated stored constraints, and how many neighbour updates actually moved a
coordinate.

Outputs
-------
Results/refinement_trajectory_raw.csv
Results/refinement_trajectory_summary.csv

  python experiments/refinement_trajectory.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EXP_DIR))

from run_mds_refinement_ablation import (  # noqa: E402
    ATTRACTION,
    MOVES_PER_TICK,
    REFINE_TICKS,
    RESULTS,
    make_cfg,
)
from wsn_sim import (  # noqa: E402
    _normalize,
    _populate_nodes,
    _tick,
    _violation_stats,
    run_trial_detailed,
)

CHECKPOINTS = (0, 1, 5, 10, 25, 50, 100, 150)
N_NODES = 250
N_SEEDS = 20


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="N=250 refinement residual trajectory.")
    p.add_argument("--seeds", type=int, default=N_SEEDS)
    p.add_argument("--n", type=int, default=N_NODES)
    p.add_argument(
        "--quick",
        action="store_true",
        help="One seed only. Writes under Results/quick and does not replace manuscript CSVs.",
    )
    return p.parse_args()


def trajectory_for_seed(n: int, seed: int) -> list[dict]:
    base = run_trial_detailed(make_cfg(n, seed, refine=False))
    localized = base.localized.copy()
    # Match the ablation RNG: placement and permutation are consumed, then ticks begin.
    rng = np.random.default_rng(seed)
    _populate_nodes(make_cfg(n, seed, refine=True), rng)
    rng.permutation(n)

    rows = []
    cumulative = 0
    tick = 0
    while True:
        if tick in CHECKPOINTS or tick == 0:
            mean_v, n_viol, n_cons = _violation_stats(
                localized, base.seq, base.ref_map, base.dst_val, base.dst_id
            )
            rows.append(
                {
                    "n_nodes": n,
                    "seed": seed,
                    "connected": int(base.summary.connected),
                    "tick": tick,
                    "mean_upper_bound_violation": mean_v,
                    "n_violated_constraints": n_viol,
                    "n_stored_constraints": n_cons,
                    "fraction_violated_constraints": (
                        n_viol / n_cons if n_cons else 0.0
                    ),
                    "updates_this_tick": 0 if tick == 0 else rows_update,
                    "cumulative_updates": cumulative,
                }
            )
        if tick >= REFINE_TICKS:
            break
        tick += 1
        counter = [0]
        indices = rng.integers(0, n, size=MOVES_PER_TICK)
        _tick(
            localized,
            base.seq,
            base.ref_map,
            base.dst_val,
            base.dst_id,
            ATTRACTION,
            indices,
            update_counter=counter,
        )
        _normalize(localized, make_cfg(n, seed, refine=True))
        cumulative += counter[0]
        rows_update = counter[0]
    return rows


def summarize(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for tick, g in raw.groupby("tick", sort=True):
        rows.append(
            {
                "n_nodes": int(g["n_nodes"].iloc[0]),
                "tick": int(tick),
                "n_seeds": int(g["seed"].nunique()),
                "median_mean_violation": float(g["mean_upper_bound_violation"].median()),
                "max_mean_violation": float(g["mean_upper_bound_violation"].max()),
                "median_n_violated": float(g["n_violated_constraints"].median()),
                "median_fraction_violated": float(
                    g["fraction_violated_constraints"].median()
                ),
                "max_fraction_violated": float(g["fraction_violated_constraints"].max()),
                "median_cumulative_updates": float(g["cumulative_updates"].median()),
                "max_cumulative_updates": int(g["cumulative_updates"].max()),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    args = parse_args()
    n_seeds = 1 if args.quick else args.seeds
    out_dir = RESULTS / "quick" if args.quick else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    print(
        f"Refinement trajectory: N={args.n}, seeds=0..{n_seeds - 1}, "
        f"ticks={list(CHECKPOINTS)}"
    )
    for seed in range(n_seeds):
        seed_rows = trajectory_for_seed(args.n, seed)
        rows.extend(seed_rows)
        at0 = next(r for r in seed_rows if r["tick"] == 0)
        at_end = seed_rows[-1]
        print(
            f"  seed={seed:02d} tick0_violation={at0['mean_upper_bound_violation']:.3e} "
            f"tick{at_end['tick']}_violation={at_end['mean_upper_bound_violation']:.3e} "
            f"updates={at_end['cumulative_updates']}"
        )
    raw = pd.DataFrame(rows)
    summary = summarize(raw)
    raw_path = out_dir / "refinement_trajectory_raw.csv"
    sum_path = out_dir / "refinement_trajectory_summary.csv"
    raw.to_csv(raw_path, index=False)
    summary.to_csv(sum_path, index=False)
    print("\nSummary:")
    print(summary.to_string(index=False, float_format=lambda v: f"{v:.6g}"))
    zero = bool((summary["median_mean_violation"].abs() <= 0.0).all()) and bool(
        (summary["median_fraction_violated"].abs() <= 0.0).all()
    )
    print(
        "\nMedian violation and median violated fraction are zero at every checkpoint:"
        f" {zero}"
    )
    print("Wrote:")
    print(" ", raw_path)
    print(" ", sum_path)


if __name__ == "__main__":
    main()
