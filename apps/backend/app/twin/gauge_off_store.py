"""The replay store as it would look with one gauge switched off (ADR-056).

Each simulated gauge gets its own copy of the store, in which the gauge's readings are replaced by the estimate and
the forecasts that read it are replaced by the ones made from the estimate. The routes then work unchanged.
"""

from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd

from app.twin.copied_row import without_estimates_from_copied_readings, without_forecasts_from_copied_readings
from app.twin.node_readings import ESTIMATE_SOURCE
from app.twin.replay_store import ReplayStore


@dataclass
class GaugeOffTables:
    """What scripts.build_gauge_off wrote, for every simulated gauge."""

    estimates: pd.DataFrame  # gauge_id, observed_on, flow_cfs, low_cfs, high_cfs, truth_cfs
    forecasts: pd.DataFrame  # the forecast columns, plus gauge_id, gauge_on_cfs and average_fill_cfs
    skill: pd.DataFrame
    estimate_errors: pd.DataFrame
    forecast_errors: pd.DataFrame

    @property
    def gauges(self) -> list[str]:
        return list(self.estimates["gauge_id"].unique())

    def for_gauge(self, gauge: str) -> "GaugeOffTables":
        return GaugeOffTables(*(table[table["gauge_id"] == gauge] for table in vars(self).values()))


def read_gauge_off_tables(folder: Path) -> GaugeOffTables | None:
    """The simulation's tables, or None when scripts.build_gauge_off has not been run."""
    if not (folder / "forecast_errors.csv").exists():  # the last file the script writes
        return None
    estimates = pd.read_csv(folder / "estimates.csv")
    forecasts = pd.read_csv(folder / "forecasts.csv")
    estimates["observed_on"] = pd.to_datetime(estimates["observed_on"]).dt.date
    for column in ("issued_on", "target_on"):
        forecasts[column] = pd.to_datetime(forecasts[column]).dt.date
    estimates = without_estimates_from_copied_readings(estimates)
    forecasts = without_forecasts_from_copied_readings(forecasts)
    return GaugeOffTables(estimates, forecasts, pd.read_csv(folder / "skill.csv"),
                          pd.read_csv(folder / "estimate_errors.csv"), pd.read_csv(folder / "forecast_errors.csv"))


def switch_off(store: ReplayStore, tables: GaugeOffTables, gauge: str) -> ReplayStore:
    """`store` with every reading of `gauge` replaced by its estimate. `store` itself is not changed."""
    simulated = tables.for_gauge(gauge)
    estimated = simulated.estimates[["observed_on", "flow_cfs"]].rename(columns={"flow_cfs": "inflow_cfs"})
    estimated = estimated[estimated.observed_on.between(store.readings.observed_on.min(),
                                                        store.readings.observed_on.max())]
    estimated = estimated.assign(node_id=gauge, outflow_cfs=float("nan"), level_ft=float("nan"),
                                 source=ESTIMATE_SOURCE)
    other_gauges = store.readings[store.readings.node_id != gauge]
    readings = pd.concat([other_gauges, estimated[store.readings.columns]], ignore_index=True)

    in_window = simulated.forecasts.issued_on.between(store.forecasts.issued_on.min(), store.forecasts.issued_on.max())
    forecasts = simulated.forecasts.loc[in_window, store.forecasts.columns]
    affected = simulated.skill.node_id.unique()
    return replace(
        store,
        readings=readings.sort_values(["node_id", "observed_on"], ignore_index=True),
        forecasts=pd.concat([store.forecasts[~store.forecasts.node_id.isin(affected)], forecasts], ignore_index=True),
        skill=pd.concat([store.skill[~store.skill.node_id.isin(affected)], simulated.skill[store.skill.columns]],
                        ignore_index=True),
    )
