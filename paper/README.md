# The `paper` branch: everything needed to write the Darya paper

*Darya is a research prototype and decision-support tool, not an official flood-warning service.*

This branch gathers every Darya experiment run up to 19 Dec 2026 in one place: code, settings, pre-registered pass
bars, result tables, figures, reports, and the team's own write-ups. Negative results are kept alongside the wins.
It is a reading branch for writing the paper. It is not meant to be merged into `main`.

## Start here

1. `paper/EXPERIMENTS.md`: one index of every experiment, with its question, verdict and file locations.
2. `apps/backend/experiments/reports/SUMMARY.md`: Rounds E, N, S and R in detail (6 WAPDA gauges).
3. `experiments/FFC_RERUN.md`, `experiments/ffc_benchmark/REPORT.md`, `experiments/gnn_travel_time/REPORT.md`:
   what changed with the 19 FFC gauges.
4. `experiments/novel_methods/README.md` and `experiments/virtual_sensors/`: rain and flow virtual sensors,
   network design, warning rules.
5. `docs/PAPER_DRAFT.md`: the first paper draft (12 Dec, Rounds 1–6 only). Extend it rather than starting over.
6. `paper/sources/`: SRS, SDS, literature review, plain-language result write-ups, mid-defence material.

For the system itself: `docs/ARCHITECTURE.md`, `docs/FLOW.md`, `docs/DATA.md` (sources and their quality issues)
and `docs/DECISIONS.md` (every ADR, including the experiment rules ADR-027 to ADR-047).

## How this branch was put together

It starts from `main` at `8ae8f94` (the demo dashboard) and merges, without rewriting their history:

| Merged | At | What it brought |
|---|---|---|
| `exp/gnn-travel-time` | `e10f4d8` | The whole experiment line: `experiments` → `origin/experiments` → `exp/new-nodes-rerun` → `exp/ffc-benchmark` → `exp/gnn-travel-time`, which already contained `feat/virtual-sensor-experiments` and the pushed part of `feat/novel-methods-experiments` |
| `feat/novel-methods-experiments` | `15858f6` | 15 unpushed commits: X10–X13 and W1–W3 |
| `exp/hidden-barrage` | `4fd0ef5` | The hidden-barrage experiment |

Every local and remote branch is now contained in this one. The original branches are unchanged.

Merge fixes (the only edits to existing code): `app/forecast/reference_tables.py` keeps the readers of both sides,
`read_node_types` returns the experiments' table form, and `app/twin/river_network.py` reads the `structure`
column from it. Log and layout text in `docs/PROGRESS.md` and `apps/backend/CLAUDE.md` were combined.

Added on top, from outside git history:
- U1 (rain in gauge-free regions): code and method that were never committed. **It has not been run.**
- `paper/sources/`: the team's write-ups, as originals and Markdown.
- `paper/run_artifacts/`: small run records (logs, seeds, fitted settings) from the git-ignored run folders.

## What is not here, and why

- **Data:** raw and derived data stay out of git (root `CLAUDE.md`). The experiment rounds read the frozen
  `observations_4950843294d9.csv` and the `ffc_daily_flows` table; reports record their hashes.
- **Per-day run outputs** (~400 MB in `apps/backend/experiments/runs/`), git-ignored by ADR-027.
- **Model weights**, by the same rule.

## Caveats a paper must state

- Measured WAPDA flow exists at only 6 nodes, from July 2022. FFC adds 19 nodes, but only for July–October.
- FFC values are assumed to be known one day later, like WAPDA. This is not yet confirmed.
- Round 1 folds train on years after the test year, so those scores are an optimistic upper bound (ADR-033).
  The forward-in-time rounds (N3, N6, S, R) are the realistic ones.
- Only a handful of High-category days exist, so nothing at High or above can be tested.
