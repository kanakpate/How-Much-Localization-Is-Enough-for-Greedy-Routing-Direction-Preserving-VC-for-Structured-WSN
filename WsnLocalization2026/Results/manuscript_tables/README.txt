Generated manuscript tables and prose statistics
================================================

These files are exported from authoritative generated Results CSVs by
experiments/export_manuscript_tables.py.

Tables 2-10 and prose_statistics.csv do not use hard-coded manuscript result
numbers. Missing source files/columns cause the exporter to stop rather than
invent values.

Table 1 is a non-experimental taxonomy/positioning table. Its categorical
classification is fixed manuscript content and is not presented as a measured
simulation result.

provenance.csv records the source file(s) and derivation for each artifact.

IMPORTANT: Table 9 uses standard formatting of the generated source value.
For example, a source value of 1.246494 is exported as 1.246 at three decimals.
If a manuscript contains 1.247 instead, that manuscript cell should be reviewed;
the exporter intentionally does not force agreement with a stale/manual value.
