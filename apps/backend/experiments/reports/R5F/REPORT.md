# R5F: kernel ridge on the FFC daily flows

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (rule in `experiments/configs/R5F.toml`, written before the run):** R5C confirmed kernel ridge over ridge at Chashma outflow lead 1 and Tarbela outflow leads 3 and 7 on WAPDA (2022, 2024, 2025, 2026). Do those cells hold on the FFC daily flows, which add 9 flood seasons (Jul–Oct 2014–2018, 2020–2023), six of which no experiment had seen? And does kernel ridge help at the 13 nodes that had no measured flow before?

**Set-up:** FFC values only (own lags, dam level and flow, measured upstream outflow, season: R5's default inputs), 23 series (inflow at 19 nodes plus outflow at Tarbela, Mangla, Jinnah, Chashma), leads 1, 3 and 7. Leave one season out; the penalty and kernel width are chosen on the other seasons only (`app/forecast/season_evaluation.py`). FFC values are assumed known one day later, like WAPDA. Input: `ffc_daily_flows_clean.csv`, SHA-256 `9250b63b…c4c207`. A cell passes when the pooled difference meets the R5C minimum (+0.03 at leads 1 and 3, +0.05 at 7) with its 95% block-bootstrap interval above 0, and kernel ridge is ahead in at least 6 of 9 seasons. Files: `cell_verdicts.csv`, `paired_differences.csv`, `skill_by_season.csv`, `verdict.csv`.

## Result: not confirmed (1 of 3 named cells; the other 2 are worse)

| Cell | Pooled difference (95% interval) | Seasons ahead | R5C on WAPDA |
|---|---|---|---|
| Chashma outflow, lead 1 | **+0.07 (0.02 to 0.14)** | 8 of 9 | +0.14 to +0.36 |
| Tarbela outflow, lead 3 | −0.08 (−0.13 to −0.03) | 1 of 9 | +0.05 to +0.15 |
| Tarbela outflow, lead 7 | −0.13 (−0.22 to −0.06) | 0 of 9 | +0.13 to +0.35 |

- **Chashma lead 1 holds** on six new seasons, but the gain is about a third of the WAPDA size.
- **Tarbela outflow does not transfer.** R5C traced that gain to days with the level in the last 30 ft before full pool (above 1,520 ft). That regime is well covered here: 58% of FFC Tarbela days, 92% in August. Yet kernel ridge is behind in 8 or 9 of 9 seasons.
  - **It is the same series.** In the 2022–2023 overlap, FFC's Tarbela outflow equals WAPDA's previous-day outflow within 100 cfs on 76% of days (median difference 0). Mangla outflow matches on 97% of days. Chashma and Jinnah outflow match on neither date (median differences 5–8%), so they are separate readings.
  - **What differs is the period.** FFC has no May–June, which R5C's May–September window included. The seasons differ too.
  - **So the Tarbela outflow gain is not robust.** Treat it as unconfirmed, at least for July–October.

## The new nodes
Kernel ridge passes in 11 of 69 cells and is clearly worse in 15.

| Lead | Passes | Clearly worse |
|---|---|---|
| 1 | 6 | 2 |
| 3 | 4 | 3 |
| 7 | 1 | 10 |

- **It helps at short leads on regulated barrages.** Islam (Sutlej) is the largest: the linear ridge does worse than persistence (−0.27 at lead 1), and kernel ridge reaches +0.63. Trimmu, Sidhnai, Guddu, Jinnah inflow and Taunsa also pass at lead 1 or 3.
- **It hurts at lead 7** almost everywhere.
- So the R5C idea generalises as "nonlinear helps a day or two ahead where gates switch the flow", not as a rule for every series and lead.
