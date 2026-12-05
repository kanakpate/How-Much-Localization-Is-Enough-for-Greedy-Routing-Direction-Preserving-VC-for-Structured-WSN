"""Run the reproducibility experiments, then validate them.

Full mode regenerates the manuscript outputs for the ablation, the N=250
refinement trajectory, the supplemental noise levels, the supplemental obstacle
layouts, the distance-progress and VCap-style baselines, and the seed-level
bootstrap. It then runs validate_manuscript_results.py.

Quick mode is a smoke test. It writes under Results/quick and does not
replace manuscript CSVs or claim that those CSVs were validated.

  python experiments/run_reproducibility.py --full
  python experiments/run_reproducibility.py --quick
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="reproducibility runner.")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument(
        "--full",
        action="store_true",
        help="Regenerate manuscript outputs and validate them. This is the default.",
    )
    mode.add_argument(
        "--quick",
        action="store_true",
        help="Smoke test only. Does not overwrite manuscript CSVs.",
    )
    return p.parse_args()


def run(label: str, script: str, *args: str) -> None:
    cmd = [sys.executable, str(EXP / script), *args]
    print("\n" + "=" * 78)
    print(label)
    print("$", " ".join(cmd))
    print("=" * 78, flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> int:
    args = parse_args()
    quick = args.quick
    flag = ["--quick"] if quick else []
    if quick:
        print("QUICK MODE: smoke test only; manuscript CSVs and claims are not updated.")
    else:
        print("FULL MODE: regenerating manuscript outputs.")

    run("Table 6 matched MDS/refinement ablation", "run_mds_refinement_ablation.py", *flag)
    run("N=250 refinement residual trajectory", "refinement_trajectory.py", *flag)
    run("Supplemental coordinate noise", "extended_noise.py", *flag)
    run("Supplemental obstacle layouts", "multi_void.py", *flag)
    run("Distance-progress and VCap-style baselines", "routing_baselines.py", *flag)
    run("Seed-level bootstrap", "bootstrap_analysis.py", *flag)
    if quick:
        print("\nQuick smoke test finished. Manuscript validator was not applied.")
        return 0
    print("\n" + "=" * 78)
    print("Manuscript validator")
    print("=" * 78, flush=True)
    completed = subprocess.run(
        [sys.executable, str(EXP / "validate_manuscript_results.py")],
        cwd=ROOT,
        check=False,
    )
    return int(completed.returncode)


if __name__ == "__main__":
    sys.exit(main())
