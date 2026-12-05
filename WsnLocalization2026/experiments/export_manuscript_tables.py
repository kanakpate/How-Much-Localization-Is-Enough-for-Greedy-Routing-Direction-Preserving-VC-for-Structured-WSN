"""Export manuscript tables and prose statistics from authoritative generated results.

This script DOES NOT contain expected manuscript result numbers for Tables 2-10.
It reads the generated CSV files in Results/ and derives the displayed manuscript
tables from those files. If a required source file or required column is missing,
the script stops with an error rather than inventing a value.

Table 1 is a non-experimental positioning/taxonomy table, so its categorical text
is fixed manuscript content and is explicitly marked as such in README.txt.

Recommended workflow from WsnLocalization2026/:

    python experiments/run_all_paper_experiments.py
    python experiments/run_reproducibility.py --full
    python experiments/export_manuscript_tables.py
    python experiments/validate_manuscript_results.py

Optional:
    python experiments/export_manuscript_tables.py --results-dir Results

Outputs:
    Results/manuscript_tables/table01.csv ... table10.csv
    Results/manuscript_tables/prose_statistics.csv
    Results/manuscript_tables/provenance.csv
    Results/manuscript_tables/README.txt
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Export manuscript tables from authoritative generated result CSVs."
    )
    p.add_argument(
        "--results-dir",
        type=Path,
        default=ROOT / "Results",
        help="Results directory (default: <repo>/Results).",
    )
    p.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: <results-dir>/manuscript_tables).",
    )
    return p.parse_args()


def require_file(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(f"Required source file is missing: {path}")
    return path


def read_csv(results: Path, name: str) -> pd.DataFrame:
    path = require_file(results / name)
    return pd.read_csv(path)


def require_columns(df: pd.DataFrame, cols: Iterable[str], source: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"{source} is missing required columns: {missing}")


def fmt(x: float, digits: int = 3) -> str:
    """Conventional decimal half-up formatting from the generated numeric value.

    Using Decimal avoids Python's binary/banker's-rounding edge cases, e.g.
    0.2065 -> 0.207 and 0.7935 -> 0.794 at three decimals.
    """
    if pd.isna(x):
        return "—"
    q = Decimal("1").scaleb(-digits)  # 0.001 for digits=3
    d = Decimal(str(float(x))).quantize(q, rounding=ROUND_HALF_UP)
    return f"{d:.{digits}f}"


def fmt_intish(x: float) -> str:
    if pd.isna(x):
        return "—"
    xf = float(x)
    if abs(xf - round(xf)) < 1e-12:
        return str(int(round(xf)))
    return f"{xf:g}"


def fmt_pct_fraction(x: float, digits: int = 0) -> str:
    if pd.isna(x):
        return "—"
    return f"{100.0 * float(x):.{digits}f}%"


def percentile_bootstrap_ci(
    values,
    n_boot: int = 10_000,
    seed: int = 0,
) -> tuple[float, float, float, int]:
    """Same seed-level percentile bootstrap convention used by bootstrap_analysis.py."""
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


def write_table(
    out_dir: Path,
    number: int,
    caption: str,
    data: pd.DataFrame,
) -> Path:
    path = out_dir / f"table{number:02d}.csv"
    # Clean CSV: caption is metadata column repeated by row so the file remains self-describing.
    frame = data.copy()
    frame.insert(0, "caption", caption)
    frame.to_csv(path, index=False)
    return path


def export_table01(out_dir: Path) -> tuple[Path, list[dict]]:
    caption = (
        "Table 1. Positioning of the present study relative to common WSN "
        "localization and routing paradigms."
    )
    data = pd.DataFrame(
        [
            ["Range-based", "Usually", "Yes", "Usually no", "Background"],
            ["Range-free / DV-Hop", "Usually", "No", "Partial", "Background"],
            ["MDS relative maps", "No / optional", "Often", "Usually no", "Primary geometric baseline"],
            ["Virtual coordinates", "No", "No", "Yes", "Routing precedent"],
            ["This work", "No absolute frame", "Planned expected distances", "Yes", "Task-oriented evaluation"],
        ],
        columns=[
            "Approach",
            "Absolute anchors",
            "Physical ranging",
            "Routing-oriented",
            "Role in this study",
        ],
    )
    path = write_table(out_dir, 1, caption, data)
    prov = [{
        "artifact": "table01.csv",
        "source_file": "fixed manuscript taxonomy",
        "derivation": "Non-experimental categorical positioning table; no measured numerical claims.",
    }]
    return path, prov


def export_table02(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "param_matrix.csv"
    df = read_csv(results, src_name)
    require_columns(
        df,
        ["n_nodes", "tx_pct", "k_neighbors", "seed"],
        src_name,
    )

    def joined_ints(series: pd.Series) -> str:
        vals = sorted({int(v) for v in series.dropna().tolist()})
        return ", ".join(map(str, vals))

    seeds = sorted({int(v) for v in df["seed"].dropna()})
    seed_text = f"{seeds[0]}–{seeds[-1]}" if seeds == list(range(seeds[0], seeds[-1] + 1)) else ", ".join(map(str, seeds))

    data = pd.DataFrame(
        [
            ["N", joined_ints(df["n_nodes"]), "Density on fixed area"],
            ["Tx (% diagonal)", joined_ints(df["tx_pct"]), "Transmission-range proxy"],
            ["k", joined_ints(df["k_neighbors"]), "Stored-neighbour cap"],
            ["Seeds", seed_text, f"{len(seeds)} repetitions"],
        ],
        columns=["Factor", "Values", "Role"],
    )
    caption = "Table 2. Density-versus-transmission-range experiment matrix."
    path = write_table(out_dir, 2, caption, data)
    return path, [{
        "artifact": "table02.csv",
        "source_file": src_name,
        "derivation": "Unique factor values read directly from the generated parameter matrix.",
    }]


def export_table03(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "table_min_tx_for_degree8_soft.csv"
    df = read_csv(results, src_name)
    require_columns(
        df,
        [
            "n_nodes",
            "k_neighbors",
            "min_tx_pct",
            "range_cost_proxy",
            "soft_converge_rate",
            "mean_degree_avg",
        ],
        src_name,
    )
    g = df.loc[df["k_neighbors"] == 10].sort_values("n_nodes")
    if g.empty:
        raise ValueError(f"{src_name}: no k_neighbors=10 rows")

    # Density is derived from the documented 800x800 canvas used by this campaign.
    # Prefer param_matrix.csv to establish canvas dimensions.
    pm = read_csv(results, "param_matrix.csv")
    require_columns(pm, ["canvas_w", "canvas_h"], "param_matrix.csv")
    widths = pm["canvas_w"].dropna().unique()
    heights = pm["canvas_h"].dropna().unique()
    if len(widths) != 1 or len(heights) != 1:
        raise ValueError("param_matrix.csv must contain one fixed canvas size for Table 3")
    area = float(widths[0]) * float(heights[0])

    rows = []
    for _, r in g.iterrows():
        rows.append(
            {
                "N": int(r["n_nodes"]),
                "Density (1/px²)": f"{float(r['n_nodes']) / area:.2e}",
                "Min Tx %": fmt_intish(r["min_tx_pct"]),
                "Range-cost proxy": f"{float(r['range_cost_proxy']):.4f}" if pd.notna(r["range_cost_proxy"]) else "—",
                "Soft success": fmt_pct_fraction(r["soft_converge_rate"], 0),
                "Mean degree": fmt(r["mean_degree_avg"], 2),
            }
        )
    caption = "Table 3. Lowest tested Tx satisfying mean stored degree ≥8 and full connectivity for k=10."
    path = write_table(out_dir, 3, caption, pd.DataFrame(rows))
    return path, [{
        "artifact": "table03.csv",
        "source_file": f"{src_name}; param_matrix.csv",
        "derivation": "k=10 selected rows; density=N/(canvas_w*canvas_h); all other values read from generated soft-criterion table.",
    }]


def export_table04(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "table_min_tx_for_degree8_soft.csv"
    df = read_csv(results, src_name)
    require_columns(df, ["n_nodes", "k_neighbors", "min_tx_pct"], src_name)
    nodes = sorted({int(v) for v in df["n_nodes"].dropna()})
    rows = []
    for n in nodes:
        row = {"N": n}
        for k in (6, 10, 12):
            hit = df.loc[(df["n_nodes"] == n) & (df["k_neighbors"] == k)]
            if len(hit) != 1:
                raise ValueError(f"{src_name}: expected exactly one row for N={n}, k={k}")
            row[f"k={k} Min Tx %"] = fmt_intish(hit.iloc[0]["min_tx_pct"])
        rows.append(row)
    caption = (
        "Table 4. Sensitivity of the minimum tested Tx to stored-neighbour cap k "
        "for a target mean degree of at least eight. For k=6, the target is "
        "unreachable because the stored-neighbour degree cannot exceed the imposed cap."
    )
    path = write_table(out_dir, 4, caption, pd.DataFrame(rows))
    return path, [{
        "artifact": "table04.csv",
        "source_file": src_name,
        "derivation": "Pivot of generated minimum-Tx rows by node count and neighbour cap.",
    }]


def export_table05(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "topology_quality_summary.csv"
    df = read_csv(results, src_name)
    require_columns(
        df,
        [
            "n_nodes",
            "angle_sd_deg",
            "angle_mae_deg",
            "directional_correctness",
            "success_rate_mae_lt6",
        ],
        src_name,
    )
    wanted = [250, 500, 750, 1000, 1500, 2000]
    g = df.loc[df["n_nodes"].isin(wanted)].copy()
    if set(g["n_nodes"].astype(int)) != set(wanted):
        raise ValueError(f"{src_name}: missing one or more Table 5 node counts {wanted}")
    g = g.sort_values("n_nodes")
    data = pd.DataFrame(
        {
            "N": g["n_nodes"].astype(int),
            "SD (°)": g["angle_sd_deg"].map(lambda x: fmt(x, 2)),
            "MAE (°)": g["angle_mae_deg"].map(lambda x: fmt(x, 2)),
            "Dir. correct.": g["directional_correctness"].map(lambda x: fmt_pct_fraction(x, 1)),
            "Success MAE<6°": g["success_rate_mae_lt6"].map(lambda x: fmt_pct_fraction(x, 0)),
        }
    )
    caption = "Table 5. Directional consistency in the stable large-network region. Values are trial medians."
    path = write_table(out_dir, 5, caption, data)
    return path, [{
        "artifact": "table05.csv",
        "source_file": src_name,
        "derivation": "Rows N=250,500,750,1000,1500,2000; display formatting only.",
    }]


def export_table06(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "mds_refinement_ablation_raw.csv"
    df = read_csv(results, src_name)
    require_columns(
        df,
        [
            "n_nodes",
            "seed",
            "delta_mae_deg",
            "delta_directional_correctness_pp",
            "delta_rmse_px",
        ],
        src_name,
    )
    rows = []
    for n in (100, 250, 500):
        g = df.loc[df["n_nodes"] == n]
        if len(g) != 20:
            raise ValueError(f"{src_name}: expected 20 matched rows at N={n}, found {len(g)}")
        rows.append(
            {
                "N": n,
                "Matched seeds": int(g["seed"].nunique()),
                "Median ΔMAE (°)": fmt(g["delta_mae_deg"].median(), 2),
                "Median ΔDir. corr. (pp)": fmt(g["delta_directional_correctness_pp"].median(), 2),
                "Median ΔRMSE (px)": fmt(g["delta_rmse_px"].median(), 2),
            }
        )
    caption = (
        "Table 6. Paired ablation results: MDS+refinement minus MDS-only. "
        "Reported values are medians over 20 matched seeds."
    )
    path = write_table(out_dir, 6, caption, pd.DataFrame(rows))
    return path, [{
        "artifact": "table06.csv",
        "source_file": src_name,
        "derivation": "Medians recomputed directly from the 60-row matched raw ablation file.",
    }]


def export_table07(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    a_name = "routing_summary.csv"
    b_name = "routing_baselines_summary.csv"
    angular = read_csv(results, a_name)
    base = read_csv(results, b_name)
    required = [
        "case", "pdr", "mean_hops_delivered", "mean_stretch_delivered",
        "greedy_failure_rate", "loop_rate",
    ]
    require_columns(angular, required + ["decision_agreement"], a_name)
    require_columns(base, required, b_name)

    case_specs = [
        ("A", "Reference", angular, "A_reference", True),
        ("B", "MDS-only", angular, "B_mds_only", True),
        ("C", "MDS+refinement", angular, "C_mds_attraction", True),
        ("D", "Reference distance-progress", base, "D_reference_distance_progress", False),
        ("E", "MDS distance-progress", base, "E_mds_distance_progress", False),
        ("F", "VCap-style pure greedy", base, "F_vcap_style_pure_greedy", False),
    ]
    rows = []
    for case_letter, label, frame, key, has_agree in case_specs:
        hit = frame.loc[frame["case"] == key]
        if len(hit) != 1:
            raise ValueError(f"Table 7 source: expected exactly one {key} row, found {len(hit)}")
        r = hit.iloc[0]
        agree = "—"
        if has_agree and pd.notna(r.get("decision_agreement", np.nan)):
            agree = fmt(r["decision_agreement"], 3)
        rows.append(
            {
                "Case": case_letter,
                "Coordinates": label,
                "PDR": fmt(r["pdr"], 3),
                "Mean hops": fmt(r["mean_hops_delivered"], 3),
                "Hop stretch": fmt(r["mean_stretch_delivered"], 3),
                "Failure / loop": f"{fmt(r['greedy_failure_rate'],3)} / {fmt(r['loop_rate'],3)}",
                "Decision agreement": agree,
            }
        )
    caption = (
        "Table 7. Matched routing at N=250 (20 seeds, 500 pairs/seed; same graphs and pairs). "
        "Cases A–C use angular greedy; D–E use strict distance-progress greedy; "
        "F is the VCap-style pure-greedy hop-count virtual-coordinate baseline."
    )
    path = write_table(out_dir, 7, caption, pd.DataFrame(rows))
    return path, [
        {
            "artifact": "table07.csv",
            "source_file": a_name,
            "derivation": "Cases A-C read from generated angular-routing summary.",
        },
        {
            "artifact": "table07.csv",
            "source_file": b_name,
            "derivation": "Cases D-F read from generated baseline-routing summary.",
        },
    ]


def export_table08(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    p_name = "routing_noise_summary.csv"
    e_name = "routing_noise_extended_summary.csv"
    primary = read_csv(results, p_name)
    ext = read_csv(results, e_name)
    cols = ["noise_frac_spacing", "pdr", "mean_stretch_delivered", "stretch_std"]
    require_columns(primary, cols, p_name)
    require_columns(ext, cols, e_name)

    rows = []
    for level in (0.00, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30):
        hit = primary.loc[np.isclose(primary["noise_frac_spacing"], level)]
        if len(hit) != 1:
            raise ValueError(f"{p_name}: expected one row for noise={level}, found {len(hit)}")
        r = hit.iloc[0]
        rows.append({
            "Noise (% spacing)": int(round(100 * level)),
            "PDR": fmt(r["pdr"], 3),
            "Mean hop stretch": fmt(r["mean_stretch_delivered"], 3),
            "Stretch SD": fmt(r["stretch_std"], 3),
        })

    for level in (0.40, 0.50, 0.75, 1.00):
        hit = ext.loc[np.isclose(ext["noise_frac_spacing"], level)]
        if len(hit) != 1:
            raise ValueError(f"{e_name}: expected one row for noise={level}, found {len(hit)}")
        r = hit.iloc[0]
        rows.append({
            "Noise (% spacing)": int(round(100 * level)),
            "PDR": fmt(r["pdr"], 3),
            "Mean hop stretch": fmt(r["mean_stretch_delivered"], 3),
            "Stretch SD": fmt(r["stretch_std"], 3),
        })

    caption = (
        "Table 8. Packet delivery and hop stretch versus isotropic coordinate perturbation. "
        "Rows through 30% are the primary 10-seed campaign (300 pairs/seed); rows from "
        "40% onward are the supplemental five-seed extension (200 pairs/seed)."
    )
    path = write_table(out_dir, 8, caption, pd.DataFrame(rows))
    return path, [
        {
            "artifact": "table08.csv",
            "source_file": p_name,
            "derivation": "0-30% rows read from generated primary noise summary.",
        },
        {
            "artifact": "table08.csv",
            "source_file": e_name,
            "derivation": "40-100% rows read from generated supplemental noise summary.",
        },
    ]


def export_table09(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "routing_voids_summary.csv"
    df = read_csv(results, src_name)
    require_columns(
        df,
        [
            "case", "pdr", "greedy_failure_rate", "loop_rate",
            "mean_stretch_delivered", "decision_agreement",
        ],
        src_name,
    )
    specs = [
        ("Reference", "A_reference"),
        ("MDS-only", "B_mds_only"),
        ("MDS+refinement", "C_mds_attraction"),
    ]
    rows = []
    for label, key in specs:
        hit = df.loc[df["case"] == key]
        if len(hit) != 1:
            raise ValueError(f"{src_name}: expected one row for {key}, found {len(hit)}")
        r = hit.iloc[0]
        rows.append({
            "Case": label,
            "PDR": fmt(r["pdr"], 3),
            "Failure rate": fmt(r["greedy_failure_rate"], 3),
            "Loop rate": fmt(r["loop_rate"], 3),
            "Hop stretch": fmt(r["mean_stretch_delivered"], 3),
            "Decision agreement": (
                "—" if pd.isna(r["decision_agreement"]) else fmt(r["decision_agreement"], 3)
            ),
        })
    caption = "Table 9. Greedy routing with a central communication void (N=250, 10 seeds, 300 pairs/seed)."
    path = write_table(out_dir, 9, caption, pd.DataFrame(rows))
    return path, [{
        "artifact": "table09.csv",
        "source_file": src_name,
        "derivation": "All displayed values read directly from generated central-void summary using standard 3-decimal formatting.",
    }]


def export_table10(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    src_name = "routing_multivoid_summary.csv"
    df = read_csv(results, src_name)
    require_columns(df, ["layout", "layout_label", "case", "pdr"], src_name)
    layouts = ["central_wide", "left_offset", "two_voids"]
    cases = [
        ("Reference PDR", "A_reference"),
        ("MDS-only PDR", "B_mds_only"),
        ("MDS+refinement PDR", "C_mds_attraction"),
    ]
    rows = []
    for layout in layouts:
        g = df.loc[df["layout"] == layout]
        if g.empty:
            raise ValueError(f"{src_name}: missing layout {layout}")
        row = {"Obstacle layout": str(g.iloc[0]["layout_label"])}
        for col, case in cases:
            hit = g.loc[g["case"] == case]
            if len(hit) != 1:
                raise ValueError(f"{src_name}: expected one {layout}/{case} row, found {len(hit)}")
            row[col] = fmt(hit.iloc[0]["pdr"], 3)
        rows.append(row)
    caption = "Table 10. Supplemental paired obstacle layouts (N=250, 5 seeds, 100 connected pairs/seed)."
    path = write_table(out_dir, 10, caption, pd.DataFrame(rows))
    return path, [{
        "artifact": "table10.csv",
        "source_file": src_name,
        "derivation": "PDR pivot by generated obstacle layout and routing case.",
    }]


def find_boot_ci(
    boot: pd.DataFrame,
    campaign: str,
    case: str,
    metric: str,
) -> tuple[float, float, float, int]:
    hit = boot.loc[
        (boot["campaign"] == campaign)
        & (boot["case"] == case)
        & (boot["metric"] == metric)
    ]
    if len(hit) != 1:
        raise ValueError(
            f"routing_bootstrap_ci.csv: expected one row for "
            f"{campaign}/{case}/{metric}, found {len(hit)}"
        )
    r = hit.iloc[0]
    return float(r["mean"]), float(r["ci95_low"]), float(r["ci95_high"]), int(r["n_seeds"])


def export_prose_statistics(results: Path, out_dir: Path) -> tuple[Path, list[dict]]:
    rows: list[dict] = []
    provenance: list[dict] = []

    def add(section: str, item: str, case: str, value: str, notes: str, source: str) -> None:
        rows.append({
            "section": section,
            "item": item,
            "case": case,
            "value": value,
            "notes": notes,
            "source_file": source,
        })

    # Section 5.2: recompute N=250 mean and seed bootstrap CI from raw topology trials.
    tq_name = "topology_quality_raw.csv"
    tq = read_csv(results, tq_name)
    require_columns(tq, ["n_nodes", "angle_mae_deg", "directional_correctness"], tq_name)
    g250 = tq.loc[tq["n_nodes"] == 250]
    if len(g250) != 20:
        raise ValueError(f"{tq_name}: expected 20 N=250 rows, found {len(g250)}")
    mae_mean, mae_lo, mae_hi, mae_n = percentile_bootstrap_ci(g250["angle_mae_deg"].to_numpy())
    dir_mean, dir_lo, dir_hi, dir_n = percentile_bootstrap_ci(g250["directional_correctness"].to_numpy())
    add("5.2", "mean edge-direction MAE at N=250", "topology", f"{mae_mean:.3f} deg",
        f"seed mean; n={mae_n}", tq_name)
    add("5.2", "MAE bootstrap 95% CI", "N=250", f"[{mae_lo:.3f}, {mae_hi:.3f}] deg",
        "10,000 seed-level percentile bootstrap resamples; RNG seed 0", tq_name)
    add("5.2", "mean directional correctness", "N=250", f"{100*dir_mean:.1f}%",
        f"seed mean; n={dir_n}", tq_name)
    add("5.2", "directional-correctness bootstrap 95% CI", "N=250",
        f"[{100*dir_lo:.1f}%, {100*dir_hi:.1f}%]",
        "10,000 seed-level percentile bootstrap resamples; RNG seed 0", tq_name)

    # Section 5.3: derive ranges and tolerance counts from ablation summary/raw.
    ab_raw_name = "mds_refinement_ablation_raw.csv"
    ab_sum_name = "mds_refinement_ablation_summary.csv"
    ab_raw = read_csv(results, ab_raw_name)
    ab_sum = read_csv(results, ab_sum_name)
    require_columns(
        ab_raw,
        ["n_nodes", "delta_mae_deg", "delta_directional_correctness_pp", "delta_rmse_px"],
        ab_raw_name,
    )
    require_columns(
        ab_sum,
        [
            "n_nodes", "delta_mae_min", "delta_mae_max", "mae_better", "mae_unchanged",
            "mae_worse", "dir_unchanged", "dir_worse", "rmse_better", "rmse_unchanged",
            "rmse_worse", "tolerance",
        ],
        ab_sum_name,
    )
    tol_values = ab_sum["tolerance"].dropna().unique()
    if len(tol_values) != 1:
        raise ValueError(f"{ab_sum_name}: expected one tolerance value, found {tol_values}")
    tol = float(tol_values[0])
    add("5.3", "tolerance", "ablation", f"{tol:.0e}",
        "absolute; smaller/equal-magnitude differences counted as unchanged", ab_sum_name)
    for n in (100, 250, 500):
        r = ab_sum.loc[ab_sum["n_nodes"] == n]
        if len(r) != 1:
            raise ValueError(f"{ab_sum_name}: expected one N={n} row")
        r = r.iloc[0]
        add("5.3", "delta MAE range", f"N={n}",
            f"[{float(r['delta_mae_min']):.3f}, {float(r['delta_mae_max']):.3f}] deg",
            "refined minus MDS-only", ab_sum_name)
        add("5.3", "MAE better/unchanged/worse", f"N={n}",
            f"{int(r['mae_better'])}/{int(r['mae_unchanged'])}/{int(r['mae_worse'])}",
            "of 20 matched seeds", ab_sum_name)
        add("5.3", "RMSE better/unchanged/worse", f"N={n}",
            f"{int(r['rmse_better'])}/{int(r['rmse_unchanged'])}/{int(r['rmse_worse'])}",
            "of 20 matched seeds", ab_sum_name)
        add("5.3", "directional correctness unchanged/worse", f"N={n}",
            f"{int(r['dir_unchanged'])}/{int(r['dir_worse'])}",
            "unchanged / worse", ab_sum_name)

    traj_name = "refinement_trajectory_summary.csv"
    traj = read_csv(results, traj_name)
    require_columns(
        traj,
        [
            "tick", "median_mean_violation", "max_mean_violation",
            "median_n_violated", "median_fraction_violated",
            "median_cumulative_updates", "max_cumulative_updates",
        ],
        traj_name,
    )
    add("5.3", "trajectory median mean violation", "N=250", fmt(traj["median_mean_violation"].max(), 6),
        "maximum of checkpoint medians; zero means every reported checkpoint median is zero", traj_name)
    add("5.3", "trajectory maximum transient mean violation", "N=250",
        f"{traj['max_mean_violation'].max():.6f}", "maximum across seeds/checkpoints", traj_name)
    add("5.3", "trajectory maximum cumulative effective updates", "N=250",
        str(int(traj["max_cumulative_updates"].max())), "maximum across seeds/checkpoints", traj_name)

    # Sections 5.4 and 5.6: use generated bootstrap CI file.
    boot_name = "routing_bootstrap_ci.csv"
    boot = read_csv(results, boot_name)
    require_columns(
        boot,
        ["campaign", "case", "metric", "n_seeds", "mean", "ci95_low", "ci95_high"],
        boot_name,
    )
    boot_specs = [
        ("5.4", "hop-stretch bootstrap 95% CI", "A reference", "open_graph_angular", "A_reference", "mean_stretch_delivered"),
        ("5.4", "hop-stretch bootstrap 95% CI", "B MDS-only", "open_graph_angular", "B_mds_only", "mean_stretch_delivered"),
        ("5.4", "hop-stretch bootstrap 95% CI", "C MDS+refinement", "open_graph_angular", "C_mds_attraction", "mean_stretch_delivered"),
        ("5.4", "next-hop agreement bootstrap 95% CI", "B MDS-only", "open_graph_angular", "B_mds_only", "decision_agreement"),
        ("5.4", "distance-progress stretch bootstrap 95% CI", "D reference", "open_graph_baselines", "D_reference_distance_progress", "mean_stretch_delivered"),
        ("5.4", "distance-progress stretch bootstrap 95% CI", "E MDS", "open_graph_baselines", "E_mds_distance_progress", "mean_stretch_delivered"),
        ("5.4", "VCap-style PDR bootstrap 95% CI", "F", "open_graph_baselines", "F_vcap_style_pure_greedy", "pdr"),
        ("5.4", "VCap-style stretch bootstrap 95% CI", "F", "open_graph_baselines", "F_vcap_style_pure_greedy", "mean_stretch_delivered"),
        ("5.6", "central-void PDR bootstrap 95% CI", "reference", "central_void", "A_reference", "pdr"),
        ("5.6", "central-void PDR bootstrap 95% CI", "MDS-only", "central_void", "B_mds_only", "pdr"),
        ("5.6", "central-void PDR bootstrap 95% CI", "MDS+refinement", "central_void", "C_mds_attraction", "pdr"),
        ("5.6", "central-void stretch bootstrap 95% CI", "reference", "central_void", "A_reference", "mean_stretch_delivered"),
        ("5.6", "central-void stretch bootstrap 95% CI", "MDS-only", "central_void", "B_mds_only", "mean_stretch_delivered"),
        ("5.6", "central-void stretch bootstrap 95% CI", "MDS+refinement", "central_void", "C_mds_attraction", "mean_stretch_delivered"),
    ]
    for section, item, case_label, campaign, case, metric in boot_specs:
        mean, lo, hi, n = find_boot_ci(boot, campaign, case, metric)
        if metric == "decision_agreement":
            value = f"{mean:.3f}; 95% CI [{lo:.3f}, {hi:.3f}]"
        else:
            value = f"[{lo:.3f}, {hi:.3f}]"
        add(section, item, case_label, value, f"seed-level; n={n}", boot_name)

    # VCap displayed point estimates from generated summary.
    rb_name = "routing_baselines_summary.csv"
    rb = read_csv(results, rb_name)
    require_columns(
        rb,
        ["case", "pdr", "mean_hops_delivered", "mean_stretch_delivered", "greedy_failure_rate", "loop_rate"],
        rb_name,
    )
    f = rb.loc[rb["case"] == "F_vcap_style_pure_greedy"]
    if len(f) != 1:
        raise ValueError(f"{rb_name}: expected one VCap case")
    f = f.iloc[0]
    add("5.4", "VCap-style PDR", "F", fmt(f["pdr"], 3), "generated point estimate", rb_name)
    add("5.4", "VCap-style mean hops", "F", fmt(f["mean_hops_delivered"], 3), "delivered routes", rb_name)
    add("5.4", "VCap-style stretch among delivered", "F", fmt(f["mean_stretch_delivered"], 3), "delivered routes", rb_name)
    add("5.4", "VCap-style failure rate", "F", fmt(f["greedy_failure_rate"], 3),
        f"loop rate {fmt(f['loop_rate'],3)}", rb_name)

    # Section 5.5: derive supplemental baseline and acceptance boundary from extended summary.
    ne_name = "routing_noise_extended_summary.csv"
    ne = read_csv(results, ne_name)
    require_columns(
        ne,
        [
            "noise_frac_spacing", "pdr", "mean_stretch_delivered", "stretch_std",
            "zero_noise_mean_stretch", "stretch_limit", "accepted",
        ],
        ne_name,
    )
    z = ne.loc[np.isclose(ne["noise_frac_spacing"], 0.0)]
    if len(z) != 1:
        raise ValueError(f"{ne_name}: expected one zero-noise row")
    z = z.iloc[0]
    add("5.5", "supplemental zero-noise stretch", "5 seeds",
        f"{float(z['zero_noise_mean_stretch']):.4f}",
        f"5% inflation limit {float(z['stretch_limit']):.4f}", ne_name)
    add("5.5", "acceptance rule", "supplemental noise",
        f"PDR >= 0.99 and stretch <= {float(z['stretch_limit']):.4f}",
        "limit is 1.05 × generated supplemental zero-noise stretch", ne_name)
    for level in (0.40, 0.50, 0.75, 1.00):
        h = ne.loc[np.isclose(ne["noise_frac_spacing"], level)]
        if len(h) != 1:
            raise ValueError(f"{ne_name}: expected one row for noise={level}")
        r = h.iloc[0]
        add("5.5", "supplemental noise result", f"{int(level*100)}%",
            f"PDR={float(r['pdr']):.3f}; stretch={float(r['mean_stretch_delivered']):.3f}; SD={float(r['stretch_std']):.3f}; accepted={bool(r['accepted'])}",
            "generated supplemental campaign", ne_name)

    prose = pd.DataFrame(rows)
    path = out_dir / "prose_statistics.csv"
    prose.to_csv(path, index=False)

    provenance.append({
        "artifact": "prose_statistics.csv",
        "source_file": "multiple generated raw/summary/bootstrap CSVs; see source_file column",
        "derivation": "All numerical prose statistics recomputed/read from generated data; no hard-coded manuscript result values.",
    })
    return path, provenance


def main() -> int:
    args = parse_args()
    results = args.results_dir.resolve()
    out_dir = (args.output_dir or (results / "manuscript_tables")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    provenance: list[dict] = []
    created: list[Path] = []

    exporters = [
        lambda: export_table01(out_dir),
        lambda: export_table02(results, out_dir),
        lambda: export_table03(results, out_dir),
        lambda: export_table04(results, out_dir),
        lambda: export_table05(results, out_dir),
        lambda: export_table06(results, out_dir),
        lambda: export_table07(results, out_dir),
        lambda: export_table08(results, out_dir),
        lambda: export_table09(results, out_dir),
        lambda: export_table10(results, out_dir),
        lambda: export_prose_statistics(results, out_dir),
    ]

    for fn in exporters:
        path, prov = fn()
        created.append(path)
        provenance.extend(prov)
        print(f"WROTE  {path}")

    prov_path = out_dir / "provenance.csv"
    pd.DataFrame(provenance).to_csv(prov_path, index=False)
    created.append(prov_path)

    readme = out_dir / "README.txt"
    readme.write_text(
        "Generated manuscript tables and prose statistics\n"
        "================================================\n\n"
        "These files are exported from authoritative generated Results CSVs by\n"
        "experiments/export_manuscript_tables.py.\n\n"
        "Tables 2-10 and prose_statistics.csv do not use hard-coded manuscript result\n"
        "numbers. Missing source files/columns cause the exporter to stop rather than\n"
        "invent values.\n\n"
        "Table 1 is a non-experimental taxonomy/positioning table. Its categorical\n"
        "classification is fixed manuscript content and is not presented as a measured\n"
        "simulation result.\n\n"
        "provenance.csv records the source file(s) and derivation for each artifact.\n\n"
        "IMPORTANT: Table 9 uses standard formatting of the generated source value.\n"
        "For example, a source value of 1.246494 is exported as 1.246 at three decimals.\n"
        "If a manuscript contains 1.247 instead, that manuscript cell should be reviewed;\n"
        "the exporter intentionally does not force agreement with a stale/manual value.\n",
        encoding="utf-8",
    )
    created.append(readme)

    print()
    print(f"Export complete: {len(created)} files written to {out_dir}")
    print("No generated Results CSV was modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
