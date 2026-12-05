"""Assert regenerated CSVs against the current manuscript claims.

Every check is recomputed from the CSV contents. Expected manuscript numbers
are the claims under test; this script never rewrites result CSVs.

Run:
    python experiments/validate_manuscript_results.py

Exit status is 0 only when every check passes.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

EXP_DIR = Path(__file__).resolve().parent
ROOT = EXP_DIR.parent
sys.path.insert(0, str(EXP_DIR))

from bootstrap_analysis import percentile_bootstrap_ci  # noqa: E402
from run_mds_refinement_ablation import TOL, tolerance_counts  # noqa: E402

RESULTS = ROOT / "Results"


# ---------------------------------------------------------------------------
# Manuscript claims to validate
# ---------------------------------------------------------------------------

# Table 6: tolerance-based paired counts.
TABLE6_MAE = {
    100: (4, 13, 3),
    250: (2, 17, 1),
    500: (9, 9, 2),
}
TABLE6_RMSE = {
    100: (4, 13, 3),
    250: (1, 17, 2),
    500: (6, 9, 5),
}
TABLE6_DIR_UNCHANGED = {100: 16, 250: 20, 500: 20}
TABLE6_DIR_WORSE = {100: 4, 250: 0, 500: 0}

# Table 7: angular-routing cases A-C.
TABLE7_ANGULAR = {
    "A_reference": {
        "pdr": 1.000,
        "hops": 4.469,
        "stretch": 1.147,
        "fail": 0.000,
        "loop": 0.000,
    },
    "B_mds_only": {
        "pdr": 1.000,
        "hops": 4.457,
        "stretch": 1.143,
        "fail": 0.000,
        "loop": 0.000,
        "agree": 0.895,
    },
    "C_mds_attraction": {
        "pdr": 1.000,
        "hops": 4.457,
        "stretch": 1.143,
        "fail": 0.000,
        "loop": 0.000,
        "agree": 0.895,
    },
}

# Table 7: distance-progress cases D-E.
TABLE7_DISTANCE = {
    "D_reference_distance_progress": {
        "pdr": 1.000,
        "hops": 3.892,
        "stretch": 1.004,
        "fail": 0.000,
    },
    "E_mds_distance_progress": {
        "pdr": 1.000,
        "hops": 3.896,
        "stretch": 1.004,
        "fail": 0.000,
    },
}

# Table 7: latest regenerated VCap-style result.
TABLE7_VCAP = {
    "pdr": 0.2065,       # manuscript displays 0.207
    "hops": 3.8444,      # manuscript displays 3.844
    "stretch": 1.0633,   # manuscript displays 1.063
    "fail": 0.7935,      # manuscript displays 0.794
    "loop": 0.0000,
}

# Table 8: primary 0-30% campaign.
TABLE8_PRIMARY = {
    0.00: (1.000, 1.142, 0.011),
    0.02: (1.000, 1.142, 0.010),
    0.05: (1.000, 1.141, 0.013),
    0.10: (1.000, 1.143, 0.012),
    0.15: (1.000, 1.148, 0.013),
    0.20: (1.000, 1.152, 0.010),
    0.30: (1.000, 1.167, 0.014),
}

# Table 8: latest regenerated supplemental 40-100% campaign.
# Tuple = (PDR, mean hop stretch, stretch SD)
TABLE8_EXTENDED = {
    0.40: (1.000, 1.182, 0.017),
    0.50: (0.998, 1.211, 0.014),
    0.75: (0.950, 1.292, 0.027),
    1.00: (0.823, 1.353, 0.020),
}

# Table 9: central void.
TABLE9 = {
    "A_reference": {
        "pdr": 0.917,
        "fail": 0.083,
        "loop": 0.083,
        "stretch": 1.246,
    },
    "B_mds_only": {
        "pdr": 0.999,
        "fail": 0.001,
        "loop": 0.001,
        "stretch": 1.214,
        "agree": 0.493,
    },
    "C_mds_attraction": {
        "pdr": 0.997,
        "fail": 0.003,
        "loop": 0.003,
        "stretch": 1.225,
        "agree": 0.473,
    },
}

# Table 10: latest regenerated multi-void values.
TABLE10 = {
    "central_wide": {
        "A_reference": 0.674,
        "B_mds_only": 1.000,
        "C_mds_attraction": 0.964,
    },
    "left_offset": {
        "A_reference": 0.884,
        "B_mds_only": 0.992,
        "C_mds_attraction": 0.992,
    },
    "two_voids": {
        "A_reference": 0.808,
        "B_mds_only": 0.936,
        "C_mds_attraction": 0.932,
    },
}

# Seed-bootstrap intervals reported in the manuscript text,
# rounded to three decimals.
BOOT_ANGULAR = {
    ("A_reference", "mean_stretch_delivered"): (1.143, 1.150),
    ("B_mds_only", "mean_stretch_delivered"): (1.139, 1.148),
    ("C_mds_attraction", "mean_stretch_delivered"): (1.139, 1.148),
    ("B_mds_only", "decision_agreement"): (0.891, 0.898),
}

BOOT_DISTANCE = {
    ("D_reference_distance_progress", "mean_stretch_delivered"): (1.003, 1.004),
    ("E_mds_distance_progress", "mean_stretch_delivered"): (1.004, 1.005),
}

# Latest regenerated VCap bootstrap CIs.
BOOT_VCAP = {
    ("F_vcap_style_pure_greedy", "pdr"): (0.196, 0.217),
    ("F_vcap_style_pure_greedy", "mean_stretch_delivered"): (1.056, 1.071),
}

BOOT_VOID = {
    ("A_reference", "pdr"): (0.897, 0.934),
    ("B_mds_only", "pdr"): (0.998, 1.000),
    ("C_mds_attraction", "pdr"): (0.995, 0.999),
    ("A_reference", "mean_stretch_delivered"): (1.233, 1.261),
    ("B_mds_only", "mean_stretch_delivered"): (1.199, 1.226),
    ("C_mds_attraction", "mean_stretch_delivered"): (1.206, 1.242),
}


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []

    def add(self, name: str, ok: bool, detail: str) -> None:
        status = "PASS" if ok else "FAIL"
        self.rows.append((status, name, detail))
        print(f"{status}  {name}: {detail}")

    @property
    def ok(self) -> bool:
        return all(status == "PASS" for status, _, _ in self.rows)


def _load(name: str) -> pd.DataFrame | None:
    path = RESULTS / name
    if not path.exists():
        return None
    return pd.read_csv(path)


def _near(actual: float, expected: float, ndigits: int = 3) -> bool:
    """Compare values using the tolerance implied by manuscript rounding.

    This avoids binary floating-point edge cases such as 0.7935000000000001
    versus 0.7935, which are scientifically identical at three decimals but
    can round differently under Python's round() behavior.
    """
    if not np.isfinite(actual) or not np.isfinite(expected):
        return False

    tolerance = 0.5 * (10 ** (-ndigits)) + 1e-12
    return abs(float(actual) - float(expected)) <= tolerance


def _case_metrics(frame: pd.DataFrame, case: str) -> pd.Series | None:
    hit = frame.loc[frame["case"] == case]
    if hit.empty:
        return None
    return hit.iloc[0]


def check_table6(report: Report) -> None:
    raw = _load("mds_refinement_ablation_raw.csv")
    if raw is None:
        report.add("Table 6", False, "mds_refinement_ablation_raw.csv is missing")
        return

    expected_n = 60
    sizes = [100, 250, 500]
    seeds = set(range(20))

    complete = (
        len(raw) == expected_n
        and set(raw["n_nodes"].unique()) == set(sizes)
        and all(set(g["seed"].tolist()) == seeds for _, g in raw.groupby("n_nodes"))
    )

    report.add(
        "Table 6 grid",
        complete,
        f"{len(raw)} paired trials; N/seed grid "
        + ("complete" if complete else "incomplete"),
    )

    medians_ok = True
    details: list[str] = []

    for n, g in raw.groupby("n_nodes"):
        for col, label in (
            ("delta_mae_deg", "dMAE"),
            ("delta_directional_correctness_pp", "dDir"),
            ("delta_rmse_px", "dRMSE"),
        ):
            rounded = round(float(g[col].median()), 2)
            details.append(f"N={int(n)} {label}={rounded:.2f}")
            if abs(rounded) != 0.0:
                medians_ok = False

    report.add("Table 6 medians", medians_ok, "; ".join(details))

    counts = tolerance_counts(raw)
    count_ok = True
    count_bits: list[str] = []

    for _, row in counts.iterrows():
        n = int(row["n_nodes"])

        mae = (
            int(row["mae_better"]),
            int(row["mae_unchanged"]),
            int(row["mae_worse"]),
        )
        rmse = (
            int(row["rmse_better"]),
            int(row["rmse_unchanged"]),
            int(row["rmse_worse"]),
        )

        count_bits.append(
            f"N={n} MAE {mae[0]}/{mae[1]}/{mae[2]} "
            f"RMSE {rmse[0]}/{rmse[1]}/{rmse[2]} "
            f"dir unchanged {int(row['dir_unchanged'])} "
            f"worse {int(row['dir_worse'])}"
        )

        if mae != TABLE6_MAE[n]:
            count_ok = False
        if rmse != TABLE6_RMSE[n]:
            count_ok = False
        if int(row["dir_unchanged"]) != TABLE6_DIR_UNCHANGED[n]:
            count_ok = False
        if int(row["dir_worse"]) != TABLE6_DIR_WORSE[n]:
            count_ok = False

        if sum(mae) != 20 or sum(rmse) != 20:
            count_ok = False

    report.add(
        "Table 6 tolerance counts",
        count_ok,
        f"TOL={TOL}; " + "; ".join(count_bits),
    )


def check_table7(report: Report) -> None:
    angular = _load("routing_summary.csv")

    if angular is None:
        report.add("Table 7 angular", False, "routing_summary.csv is missing")
    else:
        ok = True
        bits: list[str] = []

        for case, expect in TABLE7_ANGULAR.items():
            row = _case_metrics(angular, case)

            if row is None:
                ok = False
                bits.append(f"{case} missing")
                continue

            checks = [
                _near(row["pdr"], expect["pdr"]),
                _near(row["mean_hops_delivered"], expect["hops"]),
                _near(row["mean_stretch_delivered"], expect["stretch"]),
                _near(row["greedy_failure_rate"], expect["fail"]),
                _near(row["loop_rate"], expect["loop"]),
            ]

            if "agree" in expect:
                checks.append(_near(row["decision_agreement"], expect["agree"]))

            ok = ok and all(checks)

            bits.append(
                f"{case[0]} PDR={row['pdr']:.3f} "
                f"stretch={row['mean_stretch_delivered']:.3f}"
            )

        report.add("Table 7 angular", ok, "; ".join(bits))

    base = _load("routing_baselines_summary.csv")

    if base is None:
        report.add(
            "Table 7 distance-progress",
            False,
            "routing_baselines_summary.csv is missing",
        )
        report.add(
            "Table 7 VCap-style",
            False,
            "routing_baselines_summary.csv is missing",
        )
        return

    ok = True
    bits = []

    for case, expect in TABLE7_DISTANCE.items():
        row = _case_metrics(base, case)

        if row is None:
            ok = False
            bits.append(f"{case} missing")
            continue

        checks = [
            _near(row["pdr"], expect["pdr"]),
            _near(row["mean_hops_delivered"], expect["hops"]),
            _near(row["mean_stretch_delivered"], expect["stretch"]),
            _near(row["greedy_failure_rate"], expect["fail"]),
        ]

        ok = ok and all(checks)

        bits.append(
            f"{case[0]} PDR={row['pdr']:.3f} "
            f"hops={row['mean_hops_delivered']:.3f} "
            f"stretch={row['mean_stretch_delivered']:.3f}"
        )

    report.add("Table 7 distance-progress", ok, "; ".join(bits))

    row = _case_metrics(base, "F_vcap_style_pure_greedy")

    if row is None:
        report.add("Table 7 VCap-style", False, "case F missing")
    else:
        ok = all(
            [
                _near(row["pdr"], TABLE7_VCAP["pdr"]),
                _near(row["mean_hops_delivered"], TABLE7_VCAP["hops"]),
                _near(row["mean_stretch_delivered"], TABLE7_VCAP["stretch"]),
                _near(row["greedy_failure_rate"], TABLE7_VCAP["fail"]),
                _near(row["loop_rate"], TABLE7_VCAP["loop"]),
            ]
        )

        report.add(
            "Table 7 VCap-style",
            ok,
            f"PDR={row['pdr']:.3f} "
            f"hops={row['mean_hops_delivered']:.3f} "
            f"stretch={row['mean_stretch_delivered']:.3f} "
            f"fail={row['greedy_failure_rate']:.3f} "
            f"loop={row['loop_rate']:.3f}",
        )


def check_table8(report: Report) -> None:
    primary = _load("routing_noise_summary.csv")

    if primary is None:
        report.add("Table 8 primary", False, "routing_noise_summary.csv is missing")
    else:
        ok = True
        bits: list[str] = []

        for level, (pdr, stretch, sd) in TABLE8_PRIMARY.items():
            hit = primary.loc[np.isclose(primary["noise_frac_spacing"], level)]

            if hit.empty:
                ok = False
                bits.append(f"{100 * level:.0f}% missing")
                continue

            row = hit.iloc[0]

            checks = [
                _near(row["pdr"], pdr),
                _near(row["mean_stretch_delivered"], stretch),
                _near(row["stretch_std"], sd),
            ]

            ok = ok and all(checks)

            bits.append(
                f"{100 * level:.0f}% "
                f"PDR={row['pdr']:.3f} "
                f"stretch={row['mean_stretch_delivered']:.3f}"
            )

        report.add("Table 8 primary 0-30%", ok, "; ".join(bits))

    extended = _load("routing_noise_extended_summary.csv")

    if extended is None:
        report.add(
            "Table 8 extended",
            False,
            "routing_noise_extended_summary.csv is missing",
        )
        return

    zero = extended.loc[np.isclose(extended["noise_frac_spacing"], 0.0)]

    if zero.empty:
        report.add("Table 8 extended", False, "supplemental 0% row missing")
        return

    zero_stretch = float(zero.iloc[0]["mean_stretch_delivered"])
    limit = 1.05 * zero_stretch

    ok = True
    boundary_ok = True
    bits: list[str] = []

    for level, (pdr, stretch, sd) in TABLE8_EXTENDED.items():
        hit = extended.loc[np.isclose(extended["noise_frac_spacing"], level)]

        if hit.empty:
            ok = False
            bits.append(f"{100 * level:.0f}% missing")
            continue

        row = hit.iloc[0]

        checks = [
            _near(row["pdr"], pdr),
            _near(row["mean_stretch_delivered"], stretch),
            _near(row["stretch_std"], sd),
        ]

        ok = ok and all(checks)

        accepted = bool(
            row["pdr"] >= 0.99
            and row["mean_stretch_delivered"] <= limit + 1e-12
        )

        # Manuscript operating-boundary claims:
        # 40% passes both criteria.
        # 50% retains PDR >= 0.99 but fails stretch.
        # 75% and 100% fail the PDR criterion.
        if np.isclose(level, 0.40):
            if not accepted:
                boundary_ok = False

        elif np.isclose(level, 0.50):
            if not (
                row["pdr"] >= 0.99
                and row["mean_stretch_delivered"] > limit + 1e-12
            ):
                boundary_ok = False

        elif level >= 0.75:
            if row["pdr"] >= 0.99:
                boundary_ok = False

        bits.append(
            f"{100 * level:.0f}% "
            f"PDR={row['pdr']:.3f} "
            f"stretch={row['mean_stretch_delivered']:.3f} "
            f"SD={row['stretch_std']:.3f} "
            f"accepted={accepted}"
        )

    report.add(
        "Table 8 extended",
        ok and boundary_ok,
        f"zero-noise stretch={zero_stretch:.4f}, "
        f"5% limit={limit:.4f}; "
        + "; ".join(bits),
    )


def check_table9(report: Report) -> None:
    summary = _load("routing_voids_summary.csv")

    if summary is None:
        report.add("Table 9", False, "routing_voids_summary.csv is missing")
        return

    ok = True
    bits: list[str] = []

    for case, expect in TABLE9.items():
        row = _case_metrics(summary, case)

        if row is None:
            ok = False
            bits.append(f"{case} missing")
            continue

        checks = [
            _near(row["pdr"], expect["pdr"]),
            _near(row["greedy_failure_rate"], expect["fail"]),
            _near(row["loop_rate"], expect["loop"]),
            _near(row["mean_stretch_delivered"], expect["stretch"]),
        ]

        if "agree" in expect:
            checks.append(_near(row["decision_agreement"], expect["agree"]))

        ok = ok and all(checks)

        bits.append(
            f"{case[0]} "
            f"PDR={row['pdr']:.3f} "
            f"stretch={row['mean_stretch_delivered']:.3f}"
        )

    report.add("Table 9 central void", ok, "; ".join(bits))


def check_table10(report: Report) -> None:
    summary = _load("routing_multivoid_summary.csv")

    if summary is None:
        report.add("Table 10", False, "routing_multivoid_summary.csv is missing")
        return

    ok = True
    bits: list[str] = []

    for layout, cases in TABLE10.items():
        for case, expected in cases.items():
            hit = summary.loc[
                (summary["layout"] == layout)
                & (summary["case"] == case)
            ]

            if hit.empty:
                ok = False
                bits.append(f"{layout}/{case} missing")
                continue

            actual = float(hit.iloc[0]["pdr"])
            ok = ok and _near(actual, expected)

            bits.append(
                f"{layout} {case[0]}={actual:.3f}"
            )

    report.add("Table 10 multi-void", ok, "; ".join(bits))


def check_trajectory(report: Report) -> None:
    summary = _load("refinement_trajectory_summary.csv")

    if summary is None:
        report.add(
            "Section 5.3 trajectory",
            False,
            "refinement_trajectory_summary.csv is missing",
        )
        return

    ticks = set(int(t) for t in summary["tick"])
    needed = {0, 1, 5, 10, 25, 50, 100, 150}

    zero_violation = bool(
        np.isclose(summary["median_mean_violation"], 0.0).all()
    )
    zero_fraction = bool(
        np.isclose(summary["median_fraction_violated"], 0.0).all()
    )

    ok = (
        needed.issubset(ticks)
        and zero_violation
        and zero_fraction
    )

    report.add(
        "Section 5.3 trajectory",
        ok,
        (
            "median violation and violated fraction are zero "
            "at every checkpoint"
            if ok
            else (
                f"ticks={sorted(ticks)} "
                f"zero_violation={zero_violation} "
                f"zero_fraction={zero_fraction}"
            )
        ),
    )


def _ci_close(
    low: float,
    high: float,
    low_expected: float,
    high_expected: float,
) -> bool:
    """Compare 3-decimal reported confidence intervals."""
    return (
        abs(low - low_expected) <= 0.001
        and abs(high - high_expected) <= 0.001
    )


def _check_boot(
    report: Report,
    name: str,
    frame: pd.DataFrame | None,
    n_expected: int,
    expected: dict,
) -> None:
    if frame is None:
        report.add(name, False, "per-seed CSV missing")
        return

    ok = True
    bits: list[str] = []

    # Recompute from per-seed values rather than trusting a precomputed CI CSV.
    for (case, metric), (lo_exp, hi_exp) in expected.items():
        hit = frame.loc[frame["case"] == case, metric]

        if hit.empty:
            ok = False
            bits.append(f"{case} {metric} missing")
            continue

        _mean, lo, hi, n = percentile_bootstrap_ci(hit.to_numpy())

        match = (
            _ci_close(lo, hi, lo_exp, hi_exp)
            and n == n_expected
        )

        ok = ok and match

        bits.append(
            f"{case[0]} {metric} "
            f"[{lo:.3f}, {hi:.3f}] n={n}"
        )

    report.add(name, ok, "; ".join(bits))


def check_bootstrap(report: Report) -> None:
    angular = _load("routing_per_seed.csv")
    _check_boot(
        report,
        "Section 5.4 angular bootstrap",
        angular,
        20,
        BOOT_ANGULAR,
    )

    baselines = _load("routing_baselines_per_seed.csv")

    _check_boot(
        report,
        "Section 5.4 distance-progress bootstrap",
        baselines,
        20,
        BOOT_DISTANCE,
    )

    _check_boot(
        report,
        "Section 5.4 VCap bootstrap",
        baselines,
        20,
        BOOT_VCAP,
    )

    voids = _load("routing_voids_per_seed.csv")

    _check_boot(
        report,
        "Section 5.6 void bootstrap",
        voids,
        10,
        BOOT_VOID,
    )


def main() -> int:
    report = Report()

    check_table6(report)
    check_table7(report)
    check_table8(report)
    check_table9(report)
    check_table10(report)
    check_trajectory(report)
    check_bootstrap(report)

    failed = [
        name
        for status, name, _ in report.rows
        if status == "FAIL"
    ]

    print()

    if failed:
        print(
            f"FAILED {len(failed)} check(s): "
            + ", ".join(failed)
        )
        print(
            "Regenerated CSVs were not altered "
            "to force agreement."
        )
        return 1

    print(f"ALL {len(report.rows)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
