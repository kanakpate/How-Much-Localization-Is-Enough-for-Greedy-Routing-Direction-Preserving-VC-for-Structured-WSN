"""Seed-level percentile bootstrap for N=250 routing statistics.

Routes that share a topology are not treated as independent. Each metric is
reduced to one number per seed, then resampled. The generator is NumPy's
Generator seeded with 0, independently for every series, with 10,000
resamples and a 2.5/97.5 percentile interval.

Outputs
-------
Results/routing_bootstrap_ci.csv

  python experiments/bootstrap_analysis.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

from _routing_common import RESULTS  # noqa: E402

N_BOOT = 10_000
RNG_SEED = 0
METRICS = (
    "pdr",
    "mean_hops_delivered",
    "mean_stretch_delivered",
    "greedy_failure_rate",
    "loop_rate",
    "dead_end_rate",
    "decision_agreement",
)


def percentile_bootstrap_ci(
    values,
    n_boot: int = N_BOOT,
    seed: int = RNG_SEED,
) -> tuple[float, float, float, int]:
    """Return (mean, lower, upper, n_finite) for a seed-level sample."""
    sample = np.asarray(values, dtype=np.float64)
    sample = sample[np.isfinite(sample)]
    n = int(sample.size)
    if n == 0:
        return float("nan"), float("nan"), float("nan"), 0
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, n, size=(n_boot, n))
    means = sample[draws].mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return float(sample.mean()), float(low), float(high), n


def series_rows(frame: pd.DataFrame, campaign: str) -> list[dict]:
    rows = []
    if frame is None or frame.empty:
        return rows
    for case, group in frame.groupby("case", sort=True):
        for metric in METRICS:
            if metric not in group.columns:
                continue
            mean, low, high, n = percentile_bootstrap_ci(group[metric].to_numpy())
            rows.append(
                {
                    "campaign": campaign,
                    "case": case,
                    "metric": metric,
                    "n_seeds": n,
                    "mean": mean,
                    "ci95_low": low,
                    "ci95_high": high,
                    "n_bootstrap": N_BOOT,
                    "rng_seed": RNG_SEED,
                }
            )
    return rows


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Seed-level bootstrap confidence intervals.")
    p.add_argument(
        "--quick",
        action="store_true",
        help="Read Results/quick CSVs when present and write the interval file there.",
    )
    return p.parse_args()


def _read(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        print(f"  missing {path}")
        return None
    return pd.read_csv(path)


def main() -> None:
    args = parse_args()
    folder = RESULTS / "quick" if args.quick else RESULTS
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Bootstrap from {folder} (n_boot={N_BOOT}, rng_seed={RNG_SEED})")
    rows: list[dict] = []
    angular = _read(folder / "routing_per_seed.csv")
    if angular is None and args.quick:
        angular = _read(RESULTS / "routing_per_seed.csv")
    baselines = _read(folder / "routing_baselines_per_seed.csv")
    voids = _read(folder / "routing_voids_per_seed.csv")
    if voids is None and args.quick:
        voids = _read(RESULTS / "routing_voids_per_seed.csv")
    rows.extend(series_rows(angular, "open_graph_angular"))
    rows.extend(series_rows(baselines, "open_graph_baselines"))
    rows.extend(series_rows(voids, "central_void"))
    out = pd.DataFrame(rows)
    path = folder / "routing_bootstrap_ci.csv"
    out.to_csv(path, index=False)
    if out.empty:
        print("No per-seed files were available.")
    else:
        show = out[
            out["metric"].isin(["pdr", "mean_stretch_delivered", "decision_agreement"])
        ]
        print(show.to_string(index=False, float_format=lambda v: f"{v:.6f}"))
    print("Wrote:")
    print(" ", path)


if __name__ == "__main__":
    main()
