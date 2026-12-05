# Reproducibility additions

Manuscript: **How Much Localization Is Enough for Greedy Routing? Direction-Preserving Virtual Coordinates for Structured Wireless Sensor Networks.**

Regenerate the  outputs from `WsnLocalization2026` with:

```bash
python experiments/run_reproducibility.py --full
```

The validator prints PASS or FAIL for each manuscript claim and does not rewrite expected values. Full-run notes:

- Table 6, the angular routing table, distance-progress greedy, the primary 0–30% noise study, the central-void table, the N=250 residual medians, and the seed-level bootstrap intervals agree with the manuscript at the reported rounding.
- The VCap-style pure-greedy baseline, the 40–100% noise point estimates, and the supplemental obstacle means do not match the printed table entries. The regenerated CSVs were kept. See the run report; the code was not adjusted to force those printed numbers.
- Differences of absolute value at most `1e-9` are classified as unchanged.
- The VCap-style baseline uses deterministic farthest-point landmarks and is not the original distributed VCap implementation.
- `(R/diagonal)^2.5` is a range-cost proxy, not measured radio energy.
