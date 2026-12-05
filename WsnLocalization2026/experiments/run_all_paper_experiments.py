"""Run the complete experiment suite used by the conference manuscript.

This is an orchestration script: it does not change experiment logic. Each stage
executes the existing standalone experiment script with its manuscript defaults.
The final stage runs the matched MDS-vs-refinement ablation for Table 6.

Usage:
    python experiments/run_all_paper_experiments.py

Optional:
    python experiments/run_all_paper_experiments.py --quick

``--quick`` is only a smoke test and MUST NOT be used to regenerate manuscript
numbers. It runs reduced routing/noise/void counts and skips the expensive density
and topology campaigns.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / "experiments"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run all conference-paper experiments.")
    p.add_argument(
        "--quick",
        action="store_true",
        help="Smoke test only; does not reproduce manuscript numbers.",
    )
    return p.parse_args()


def run(label: str, script: str, *args: str) -> None:
    cmd = [sys.executable, str(EXP / script), *args]
    print("\n" + "=" * 78)
    print(label)
    print("$", " ".join(cmd))
    print("=" * 78, flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> None:
    args = parse_args()
    if args.quick:
        print("QUICK MODE: smoke test only; manuscript numbers will NOT be reproduced.")
        run(
            "Routing coordinate-substitution smoke test",
            "routing_reference_vs_relative.py",
            "--seeds", "1", "--pairs", "20", "--n", "100",
        )
        run(
            "Coordinate-noise smoke test",
            "localization_noise_sensitivity.py",
            "--seeds", "1", "--pairs", "20", "--n", "100",
        )
        run(
            "Communication-void smoke test",
            "routing_voids.py",
            "--seeds", "1", "--pairs", "20", "--n", "100",
        )
        print("\nQuick smoke test completed successfully.")
        return

    run("Experiment A: 600-trial density-versus-Tx sweep", "run_density_tx_sweep.py")
    run("Postprocess Experiment A: soft thresholds, tables, figures", "make_figures_and_tables.py")
    run("Experiment B: directional/topology quality", "run_topology_quality.py")
    run("Robust topology summary / representative figure", "postprocess_topology_quality.py")
    run("Experiment C: matched MDS-vs-refinement ablation", "run_mds_refinement_ablation.py")
    run(
        "Experiment D: 10,000 paired routing cases",
        "routing_reference_vs_relative.py",
        "--seeds", "20", "--pairs", "500", "--n", "250", "--k", "10",
    )
    run(
        "Experiment E: coordinate-perturbation sensitivity",
        "localization_noise_sensitivity.py",
        "--seeds", "10", "--pairs", "300", "--n", "250", "--k", "10",
    )
    run(
        "Experiment F: central communication-void stress test",
        "routing_voids.py",
        "--seeds", "10", "--pairs", "300", "--n", "250", "--k", "10",
    )
    print("\nAll conference-paper experiments completed successfully.")
    print("Results are under:", ROOT / "Results")


if __name__ == "__main__":
    main()
