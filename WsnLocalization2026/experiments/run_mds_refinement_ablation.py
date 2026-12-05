"""Matched MDS-only vs MDS+one-sided-refinement ablation used by Table 6.

For each N in {100, 250, 500} and seed 0..19, this script creates the exact same
planned geometry, stored-neighbour graph, node permutation, and classical-MDS
initialization twice:

  A) MDS-only: zero refinement ticks
  B) MDS+refinement: 150 refinement ticks, beta=0.3

Both maps are Procrustes-aligned for diagnostic scoring only. The same sampled
source/destination decisions are used for directional-correctness scoring.

Outputs
-------
Results/mds_refinement_ablation_raw.csv
Results/mds_refinement_ablation_summary.csv
Results/table_mds_refinement_ablation.csv
"""
from __future__ import annotations

import argparse
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EXP_DIR))

from wsn_sim import (  # noqa: E402
    SimConfig, _procrustes_align, run_trial_detailed, _populate_nodes, _tick, _normalize, _mean_violation
)
from run_topology_quality import (  # noqa: E402
    guideline_angle_errors,
    directional_correctness,
)

RESULTS = ROOT / "Results"
NODE_SIZES = [100, 250, 500]
N_SEEDS = 20
K_NEIGHBORS = 10
RANGE_FACTOR = 2.8
ATTRACTION = 0.3
MOVES_PER_TICK = 200
REFINE_TICKS = 150
DIR_SAMPLES = 200
# Absolute tolerance for paired differences. Values at floating-point noise
# (for example 1e-14) are classified as unchanged, not as scientific improvements.
TOL = 1e-9


def tx_pct_for_n(n: int, canvas: int = 800) -> float:
    diag = math.sqrt(2.0 * canvas * canvas)
    spacing = math.sqrt((canvas * canvas) / n)
    r = RANGE_FACTOR * spacing
    return float(np.clip(100.0 * r / diag, 5.0, 45.0))


def make_cfg(n: int, seed: int, refine: bool) -> SimConfig:
    return SimConfig(
        n_nodes=n,
        tx_pct=tx_pct_for_n(n),
        k_neighbors=K_NEIGHBORS,
        attraction=ATTRACTION,
        moves_per_tick=MOVES_PER_TICK,
        max_ticks=REFINE_TICKS if refine else 0,
        seed=seed,
        uniform_normalize=True,
        init_mode="mds",
        early_stop=False,
    )


def score(detailed, seed: int) -> dict:
    ref_c, aligned, rmse = _procrustes_align(
        detailed.reference, detailed.localized, detailed.ref_map
    )
    errs = guideline_angle_errors(ref_c, aligned, detailed.dst_id)
    # Use an identical decision sample in both conditions.
    rng = np.random.default_rng(seed + 10_000)
    dcorr = directional_correctness(
        ref_c,
        aligned,
        detailed.dst_id,
        rng,
        n_samples=DIR_SAMPLES,
    )
    return {
        "mae_deg": float(np.mean(errs)) if len(errs) else np.nan,
        "directional_correctness": float(dcorr),
        "rmse_px": float(rmse),
        "mean_constraint_violation": float(detailed.summary.mean_constraint_violation),
    }


def run_pair(n: int, seed: int) -> dict:
    # Compute the expensive MDS initialization once, then clone that exact map for
    # refinement. This is both faster and stricter than independently rebuilding it.
    base_cfg = make_cfg(n, seed, refine=False)
    mds_only = run_trial_detailed(base_cfg)

    localized = mds_only.localized.copy()
    refine_cfg = make_cfg(n, seed, refine=True)

    # Recreate the simulator RNG state immediately after reference placement and
    # node permutation; MDS itself is deterministic and consumes no RNG samples.
    rng = np.random.default_rng(seed)
    _populate_nodes(refine_cfg, rng)
    rng.permutation(n)
    for _ in range(REFINE_TICKS):
        indices = rng.integers(0, n, size=MOVES_PER_TICK)
        _tick(
            localized, mds_only.seq, mds_only.ref_map,
            mds_only.dst_val, mds_only.dst_id, ATTRACTION, indices
        )
        _normalize(localized, refine_cfg)

    # Minimal detailed-result clone for the shared scoring function.
    from dataclasses import replace
    refined_summary = replace(
        mds_only.summary,
        mean_constraint_violation=_mean_violation(
            localized, mds_only.seq, mds_only.ref_map,
            mds_only.dst_val, mds_only.dst_id
        ),
    )
    refined = type(mds_only)(
        summary=refined_summary,
        reference=mds_only.reference,
        localized=localized,
        seq=mds_only.seq,
        ref_map=mds_only.ref_map,
        dst_id=mds_only.dst_id,
        dst_val=mds_only.dst_val,
    )

    a = score(mds_only, seed)
    b = score(refined, seed)
    return {
        "n_nodes": n,
        "seed": seed,
        "tx_pct": mds_only.summary.tx_pct,
        "connected": int(mds_only.summary.connected),
        "mds_mae_deg": a["mae_deg"],
        "refined_mae_deg": b["mae_deg"],
        "delta_mae_deg": b["mae_deg"] - a["mae_deg"],
        "mds_directional_correctness": a["directional_correctness"],
        "refined_directional_correctness": b["directional_correctness"],
        "delta_directional_correctness": (
            b["directional_correctness"] - a["directional_correctness"]
        ),
        "delta_directional_correctness_pp": 100.0 * (
            b["directional_correctness"] - a["directional_correctness"]
        ),
        "mds_rmse_px": a["rmse_px"],
        "refined_rmse_px": b["rmse_px"],
        "delta_rmse_px": b["rmse_px"] - a["rmse_px"],
        "mds_mean_violation": a["mean_constraint_violation"],
        "refined_mean_violation": b["mean_constraint_violation"],
        "delta_mean_violation": (
            b["mean_constraint_violation"] - a["mean_constraint_violation"]
        ),
    }


def _count_labels(values: np.ndarray, higher_is_better: bool) -> dict:
    """Classify paired deltas with absolute tolerance TOL.

    ``higher_is_better`` is False for error metrics (MAE, RMSE), where a
    negative delta is an improvement. It is True for directional correctness.
    """
    values = np.asarray(values, dtype=np.float64)
    unchanged = np.abs(values) <= TOL
    if higher_is_better:
        better = values > TOL
        worse = values < -TOL
    else:
        better = values < -TOL
        worse = values > TOL
    return {
        "better": int(np.sum(better)),
        "unchanged": int(np.sum(unchanged)),
        "worse": int(np.sum(worse)),
    }


def tolerance_counts(raw: pd.DataFrame) -> pd.DataFrame:
    """Recompute better/unchanged/worse counts from paired raw deltas."""
    rows = []
    for n, g in raw.groupby("n_nodes", sort=True):
        mae = _count_labels(g["delta_mae_deg"].to_numpy(), higher_is_better=False)
        direct = _count_labels(
            g["delta_directional_correctness"].to_numpy(), higher_is_better=True
        )
        rmse = _count_labels(g["delta_rmse_px"].to_numpy(), higher_is_better=False)
        rows.append(
            {
                "n_nodes": int(n),
                "matched_seeds": int(len(g)),
                "mae_better": mae["better"],
                "mae_unchanged": mae["unchanged"],
                "mae_worse": mae["worse"],
                "dir_better": direct["better"],
                "dir_unchanged": direct["unchanged"],
                "dir_worse": direct["worse"],
                "rmse_better": rmse["better"],
                "rmse_unchanged": rmse["unchanged"],
                "rmse_worse": rmse["worse"],
                "delta_mae_min": float(g["delta_mae_deg"].min()),
                "delta_mae_max": float(g["delta_mae_deg"].max()),
            }
        )
    return pd.DataFrame(rows)


def summarize(raw: pd.DataFrame) -> pd.DataFrame:
    rows = []
    counts = tolerance_counts(raw).set_index("n_nodes")
    for n, g in raw.groupby("n_nodes", sort=True):
        c = counts.loc[int(n)]
        rows.append(
            {
                "n_nodes": int(n),
                "matched_seeds": int(g["seed"].nunique()),
                "median_delta_mae_deg": float(g["delta_mae_deg"].median()),
                "median_delta_dir_corr_pp": float(
                    g["delta_directional_correctness_pp"].median()
                ),
                "median_delta_rmse_px": float(g["delta_rmse_px"].median()),
                "median_delta_mean_violation": float(
                    g["delta_mean_violation"].median()
                ),
                "delta_mae_min": float(c["delta_mae_min"]),
                "delta_mae_max": float(c["delta_mae_max"]),
                "mae_better": int(c["mae_better"]),
                "mae_unchanged": int(c["mae_unchanged"]),
                "mae_worse": int(c["mae_worse"]),
                "dir_better": int(c["dir_better"]),
                "dir_unchanged": int(c["dir_unchanged"]),
                "dir_worse": int(c["dir_worse"]),
                "rmse_better": int(c["rmse_better"]),
                "rmse_unchanged": int(c["rmse_unchanged"]),
                "rmse_worse": int(c["rmse_worse"]),
                "tolerance": TOL,
            }
        )
    return pd.DataFrame(rows)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Matched MDS-only vs MDS+refinement ablation (Table 6)."
    )
    p.add_argument(
        "--quick",
        action="store_true",
        help="Smoke test (N=100, one seed). Does not overwrite manuscript CSVs.",
    )
    return p.parse_args()


def main() -> None:
    args = parse_args()
    node_sizes = [100] if args.quick else list(NODE_SIZES)
    n_seeds = 1 if args.quick else N_SEEDS
    out_dir = RESULTS / "quick" if args.quick else RESULTS
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    jobs = [(n, seed) for n in node_sizes for seed in range(n_seeds)]
    total = len(jobs)
    done = 0
    print(
        "Running matched MDS/refinement ablation: "
        f"N={node_sizes}, seeds=0..{n_seeds - 1}, total pairs={total}"
        + (" [quick; manuscript CSVs are not overwritten]" if args.quick else "")
    )
    # MDS eigendecompositions dominate runtime. Independent seed pairs can be
    # evaluated safely in parallel; ordering is restored before writing CSVs.
    with ProcessPoolExecutor(max_workers=min(4, total)) as pool:
        futures = {pool.submit(run_pair, n, seed): (n, seed) for n, seed in jobs}
        for fut in as_completed(futures):
            row = fut.result()
            rows.append(row)
            done += 1
            print(
                f"  [{done:02d}/{total}] N={row['n_nodes']:3d} seed={row['seed']:02d} "
                f"dMAE={row['delta_mae_deg']:+.3e} deg  "
                f"dDir={row['delta_directional_correctness_pp']:+.3e} pp  "
                f"dRMSE={row['delta_rmse_px']:+.3e} px",
                flush=True,
            )

    raw = pd.DataFrame(rows).sort_values(["n_nodes", "seed"]).reset_index(drop=True)
    summary = summarize(raw)
    counts = tolerance_counts(raw)

    raw_path = out_dir / "mds_refinement_ablation_raw.csv"
    sum_path = out_dir / "mds_refinement_ablation_summary.csv"
    table_path = out_dir / "table_mds_refinement_ablation.csv"
    counts_path = out_dir / "table6_tolerance_counts.csv"
    raw.to_csv(raw_path, index=False)
    summary.to_csv(sum_path, index=False)
    counts.to_csv(counts_path, index=False)

    table = summary[
        [
            "n_nodes",
            "matched_seeds",
            "median_delta_mae_deg",
            "median_delta_dir_corr_pp",
            "median_delta_rmse_px",
        ]
    ].copy()
    # Preserve full precision in the summary file, but emit the manuscript table at 2 decimals.
    for col in (
        "median_delta_mae_deg",
        "median_delta_dir_corr_pp",
        "median_delta_rmse_px",
    ):
        rounded = table[col].round(2)
        table[col] = np.where(np.abs(rounded.to_numpy()) == 0.0, 0.0, rounded)

    table.to_csv(table_path, index=False)

    print("\nAblation summary (full precision):")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:.6g}"))
    print("\nTolerance counts recomputed from paired deltas (TOL = 1e-9):")
    print(counts.to_string(index=False))
    print("\nManuscript Table 6 values:")
    print(table.to_string(index=False))
    print("\nWrote:")
    for path in (raw_path, sum_path, table_path, counts_path):
        print(" ", path)


if __name__ == "__main__":
    main()
