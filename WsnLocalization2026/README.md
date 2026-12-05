# How Much Localization Is Enough for Greedy Routing?

## Direction-Preserving Virtual Coordinates for Structured Wireless Sensor Networks

This repository contains the simulation code, experiment scripts, reproducibility workflow, generated-result processing, and manuscript-validation utilities for the study:

**“How Much Localization Is Enough for Greedy Routing? Direction-Preserving Virtual Coordinates for Structured Wireless Sensor Networks.”**

The central question of the study is whether greedy forwarding in a wireless sensor network requires an accurate globally anchored geographic map, or whether a consistent relative directional field is sufficient.

The experiments compare:

- Reference coordinates
- Classical multidimensional scaling (MDS) coordinates
- MDS followed by one-sided asymmetric neighbour-attraction refinement
- Strict distance-progress greedy forwarding
- A VCap-style hop-count virtual-coordinate baseline

The repository also includes localization-noise experiments, communication-void experiments, multiple obstacle layouts, matched ablation studies, bootstrap confidence intervals, and automated manuscript-result validation.

---

## 1. Main idea

The localization pipeline reconstructs a relative coordinate map from expected neighbour distances.

Absolute GPS coordinates are used only as simulation ground truth. They are not supplied to the relative localization algorithm or used as routing coordinates in the GPS-denied cases.

The main pipeline is:

```text
Planned network geometry
        |
        v
Neighbour-distance constraints
        |
        v
Shortest-path distance completion
        |
        v
Classical MDS
        |
        v
Optional one-sided asymmetric refinement
        |
        v
Relative coordinate field
        |
        v
Greedy directional routing
```

The routing experiments test whether preserving relative direction is sufficient for successful greedy forwarding even when the reconstructed coordinate map is not retained in the original global geographic frame.

---

## 2. Repository structure

A typical repository layout is:

```text
WsnLocalization2026/
|
|-- experiments/
|   |-- wsn_sim.py
|   |-- run_density_tx_sweep.py
|   |-- make_figures_and_tables.py
|   |-- run_topology_quality.py
|   |-- postprocess_topology_quality.py
|   |-- run_mds_refinement_ablation.py
|   |-- refinement_trajectory.py
|   |-- routing_reference_vs_relative.py
|   |-- routing_baselines.py
|   |-- localization_noise_sensitivity.py
|   |-- extended_noise.py
|   |-- routing_voids.py
|   |-- multi_void.py
|   |-- bootstrap_analysis.py
|   |-- run_all_paper_experiments.py
|   |-- run_reproducibility.py
|   |-- export_manuscript_tables.py
|   |-- validate_manuscript_results.py
|   `-- make_frozen_numbers.py
|
|-- src/
|   |-- relative_localization.py
|   |-- asymmetric_relaxation.py
|   |-- mds_initialization.py
|   |-- greedy_directional_routing.py
|   `-- metrics.py
|
|-- Results/
|   |-- figures/
|   `-- manuscript_tables/
|
`-- README.md
```

---

## 3. Core modules

### `src/relative_localization.py`

Builds structured wireless-sensor-network layouts and constructs relative maps.

It provides:

- planned network geometry
- radio-neighbour tables
- stored nearest-neighbour constraints
- obstacle-aware connectivity
- MDS-only coordinates
- MDS-plus-refinement coordinates
- coordinate perturbation for noise experiments

### `src/mds_initialization.py`

Implements classical multidimensional scaling using shortest-path completion of the stored expected-distance graph.

For disconnected entries, a finite completion value is used so that the complete distance matrix can be embedded.

### `src/asymmetric_relaxation.py`

Implements the optional one-sided asymmetric neighbour-attraction stage.

Expected neighbour distance is treated as an upper-bound constraint.

For a violated pair, only one endpoint is moved during an elementary update.

This stage is evaluated separately through a matched MDS-only versus MDS-plus-refinement ablation.

### `src/greedy_directional_routing.py`

Implements angular greedy forwarding.

At node \(u\), with destination \(d\), the next hop is the neighbour whose direction has the smallest unsigned angular deviation from the destination direction.

The routing implementation records:

- delivered packets
- loops
- dead ends
- disconnected pairs
- hop-limit failures
- hop count
- shortest-path hop count
- hop stretch
- next-hop agreement with the reference-coordinate decision

The implementation intentionally does not add perimeter or face-routing recovery.

### `src/metrics.py`

Provides routing and directional-consistency summary metrics.

---

## 4. Density and transmission-range study

The density-versus-transmission-range experiment is run by:

```bash
python experiments/run_density_tx_sweep.py
```

The primary parameter matrix varies:

```text
N = 50, 100, 150, 200, 300

Tx range =
5%, 8%, 10%, 12%, 15%, 20%, 25%, 30%
of the canvas diagonal

Stored-neighbour cap:
k = 6, 10, 12

Seeds:
0, 1, 2, 3, 4
```

The fixed canvas is:

```text
800 x 800
```

A normalized range-cost proxy is reported as:

```text
(R / diagonal)^eta
```

with:

```text
eta = 2.5
```

This quantity is a **normalized range-cost proxy** and is not presented as measured electrical energy.

The internal and exported field name is:

```text
range_cost_proxy
```

---

## 5. Publication figures and tables

After the density sweep, run:

```bash
python experiments/make_figures_and_tables.py
```

This produces processed tables and publication figures, including:

```text
fig1_min_tx_vs_N.png
fig2_range_cost_vs_N.png
fig3_degree_vs_tx.png
fig4_soft_converge_heatmap.png
fig5_connected_vs_tx.png
```

Figure 2 reports:

```text
Normalized range-cost proxy vs density
```

with the vertical quantity:

```text
(R / diagonal)^eta
```

---

## 6. Topological and directional consistency

Run:

```bash
python experiments/run_topology_quality.py
```

The experiment evaluates the preservation of relative edge directions and greedy directional decisions across network sizes.

Typical outputs include:

```text
Results/topology_quality_raw.csv
Results/topology_quality_summary.csv
Results/table_topology_angle_mae.csv
Results/figures/fig_topology_preservation_N250.png
Results/figures/fig_topology_guidelines_overlay_N250.png
```

Reported quantities include:

- relative edge-direction MAE
- angular standard deviation
- angular coefficient of variation
- directional correctness
- Procrustes RMSE for diagnostic comparison

Procrustes alignment is used for diagnostic scoring only and is not supplied to the routing algorithm.

---

## 7. Matched MDS/refinement ablation

Run:

```bash
python experiments/run_mds_refinement_ablation.py
```

The experiment compares:

```text
A. Classical MDS only
B. Classical MDS + asymmetric refinement
```

using identical:

- planned geometries
- neighbour graphs
- node permutations
- MDS initialization
- routing-decision samples

The experiment is performed for:

```text
N = 100, 250, 500
20 matched seeds per network size
```

Outputs include:

```text
Results/mds_refinement_ablation_raw.csv
Results/mds_refinement_ablation_summary.csv
Results/table_mds_refinement_ablation.csv
Results/table6_tolerance_counts.csv
```

A numerical tolerance of:

```text
1e-9
```

is used when classifying paired changes as better, unchanged, or worse.

---

## 8. Refinement trajectory

Run:

```bash
python experiments/refinement_trajectory.py
```

This experiment records how the asymmetric refinement stage evolves over time, including constraint violations and effective updates.

It provides an audit of whether the refinement stage materially changes the MDS initialization.

---

## 9. Greedy-routing experiments

Run the reference-versus-relative routing study with:

```bash
python experiments/routing_reference_vs_relative.py
```

The principal routing cases are:

```text
A. Reference coordinates
B. MDS-only coordinates
C. MDS + refinement coordinates
```

For the main N=250 routing campaign, matched source-destination pairs are used across all coordinate cases.

Reported metrics include:

- packet delivery ratio (PDR)
- mean delivered hops
- mean hop stretch
- greedy failure rate
- loop rate
- decision agreement

---

## 10. Routing baselines

Run:

```bash
python experiments/routing_baselines.py
```

Additional routing cases include:

```text
D. Reference-coordinate strict distance-progress greedy
E. MDS-coordinate strict distance-progress greedy
F. VCap-style pure-greedy hop-count virtual coordinates
```

The VCap-style baseline uses deterministic graph-only landmark selection and hop-count virtual coordinates.

It is intended as a routing-oriented comparison and does not claim to reproduce a complete distributed VCap implementation.

---

## 11. Coordinate-noise sensitivity

Run the primary perturbation experiment with:

```bash
python experiments/localization_noise_sensitivity.py
```

Run the extended perturbation experiment with:

```bash
python experiments/extended_noise.py
```

The perturbation level is expressed as a fraction of nominal node spacing.

The supplemental acceptance criterion is:

```text
PDR >= 0.99

and

mean hop stretch <= 1.05 x zero-noise mean hop stretch
```

The experiment identifies the tested perturbation region over which greedy forwarding remains acceptable according to this criterion.

---

## 12. Communication-void experiments

Run the central-void experiment with:

```bash
python experiments/routing_voids.py
```

A central obstacle is introduced such that:

- nodes are not placed inside the obstacle
- radio links are not allowed to cross the obstacle

The same source-destination pairs are evaluated under reference, MDS-only, and MDS-plus-refinement coordinates.

Outputs include:

```text
Results/routing_voids_per_seed.csv
Results/routing_voids_summary.csv
Results/void_pdr_comparison.png
```

Additional obstacle geometries are evaluated with:

```bash
python experiments/multi_void.py
```

The supplemental layouts include:

```text
central_wide
left_offset
two_voids
```

---

## 13. Bootstrap confidence intervals

Run:

```bash
python experiments/bootstrap_analysis.py
```

The script generates seed-level percentile bootstrap confidence intervals for selected routing metrics.

The output includes:

```text
Results/routing_bootstrap_ci.csv
```

Bootstrap results are used for reported confidence intervals in the manuscript.

---

## 14. Complete experiment run

From the repository root, run:

```bash
python experiments/run_all_paper_experiments.py
```

This executes the main publication experiment sequence.

For the complete reproducibility suite, run:

```bash
python experiments/run_reproducibility.py --full
```



---

## 15. Recommended clean publication workflow

For a clean reproducibility run, first archive or remove old generated results so that historical CSV schemas are not mixed with the current outputs.

Then run:

```bash
python -m compileall experiments src
```

followed by:

```bash
python experiments/run_all_paper_experiments.py
```

then:

```bash
python experiments/run_reproducibility.py --full
```

then:

```bash
python experiments/export_manuscript_tables.py
```

and finally:

```bash
python experiments/validate_manuscript_results.py
```

Optionally generate the frozen-number audit sheet with:

```bash
python experiments/make_frozen_numbers.py
```

---

## 16. Manuscript table exporter

Run:

```bash
python experiments/export_manuscript_tables.py
```

The exporter creates:

```text
Results/manuscript_tables/table01.csv
Results/manuscript_tables/table02.csv
Results/manuscript_tables/table03.csv
Results/manuscript_tables/table04.csv
Results/manuscript_tables/table05.csv
Results/manuscript_tables/table06.csv
Results/manuscript_tables/table07.csv
Results/manuscript_tables/table08.csv
Results/manuscript_tables/table09.csv
Results/manuscript_tables/table10.csv
Results/manuscript_tables/prose_statistics.csv
Results/manuscript_tables/provenance.csv
Results/manuscript_tables/README.txt
```

The exporter reads numerical values from generated result files.

If a required source file or required column is missing, it stops with an error instead of inserting a replacement value.

This is intended to reduce transcription errors between simulation output and manuscript tables.

---

## 17. Manuscript validation

Run:

```bash
python experiments/validate_manuscript_results.py
```

The validator checks key generated results used in the manuscript.

It is recommended to run validation:

1. after the full reproducibility experiment;
2. after exporting manuscript tables;
3. immediately before preparing the final publication package.

---

## 18. Frozen-number audit

Run:

```bash
python experiments/make_frozen_numbers.py
```

This creates an audit sheet containing important numerical values and artifact hashes.

It can be used to detect accidental changes to publication outputs after the final validated experiment run.

---

## 19. Checking repository terminology

Before publishing the repository, the following searches can be used in Windows PowerShell.

Check that the obsolete proxy name is absent:




For the final repository, these searches should return no active-source matches.

---

## 20. Python requirements

The main Python packages are:

```text
numpy
pandas
matplotlib
```

A quick dependency check is:

```bash
python -c "import numpy, pandas, matplotlib; print('Packages OK')"
```

If required:

```bash
pip install numpy pandas matplotlib
```

---

## 21. Reproducibility notes

The experiments use explicitly defined random seeds.

Whenever comparisons are intended to be paired, the scripts preserve the same:

- network geometry
- graph realization
- source-destination pairs
- initialization
- perturbation conditions

Generated CSV files should be treated as the authoritative numerical source for publication tables and prose statistics.

Old generated result folders should not be mixed with a new experiment run if column names, file names, or processing scripts have changed.

---

## 22. Interpretation

The repository is designed to test a task-oriented view of localization.

The objective is not necessarily to reconstruct the original geographic coordinate frame with minimum absolute geometric error.

Instead, the experiments examine whether a relative coordinate representation preserves enough directional structure to support greedy packet forwarding.

The results therefore distinguish between:

```text
geographic reconstruction quality
```

and:

```text
routing-task adequacy
```

A relative map can be useful for routing even when it is translated, rotated, uniformly scaled, or otherwise not expressed in the original global coordinate frame.

---

## 23. Citation

If you use this repository, please cite the associated paper:

**How Much Localization Is Enough for Greedy Routing? Direction-Preserving Virtual Coordinates for Structured Wireless Sensor Networks**

Citation details will be updated after final publication.

---

## 24. License

Please add the license selected for the public repository, for example:

```text
MIT License
```

or another license appropriate to the authors' publication and institutional requirements.

---

## 25. Contact

For questions related to the implementation, experiments, or reproducibility package, please use the GitHub repository issue tracker or the corresponding-author contact information provided in the published paper.