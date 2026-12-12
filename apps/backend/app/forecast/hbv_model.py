"""R7: a small HBV-type snow-and-glacier model per headwater catchment (docs/PLAN_ROUND6.md).

Weather is ERA5 from Open-Meteo (ADR-047): per day, the mean of the catchment's points' temperature (moved to a reference
elevation with a fixed lapse rate) and precipitation. Five elevation bands of equal area; per band a degree-day snowpack,
glacier melt above GLACIER_ELEVATION_M once the snow is gone, and a soil store; then two linear reservoirs.
`simulate` runs many parameter sets (or many weather sequences) at once, one per column.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import differential_evolution

LAPSE_C_PER_KM = -6.5
GLACIER_ELEVATION_M = 4500.0
SNOW_CAP_MM = 2000.0              # snow beyond this turns to ice and leaves the store (keeps high bands finite)
ET_MM_PER_C = 0.15                 # evaporation from a full soil store per degree above 0 °C
CFS_PER_MM_KM2 = 1e3 / 86400 * 35.3147     # 1 mm/day over 1 km² in cfs

PARAMETER_BOUNDS = {               # name: (low, high)
    "threshold_c": (-2.0, 2.0),
    "snow_melt_mm_per_c": (1.0, 8.0),
    "glacier_melt_mm_per_c": (1.0, 12.0),
    "precip_factor": (0.5, 3.0),
    "field_capacity_mm": (50.0, 500.0),
    "beta": (1.0, 5.0),
    "percolation_mm": (0.0, 5.0),
    "fast_rate": (0.05, 0.5),
    "slow_rate": (0.005, 0.1),
}


@dataclass(frozen=True)
class Catchment:
    name: str
    area_km2: float
    band_elevations_m: tuple[float, ...]


CATCHMENTS = {   # fixed before calibration; areas are the published drainage areas at the gauge (approximate)
    "upper_indus": Catchment("upper_indus", 169_600, (2000, 3000, 4000, 4800, 5600)),
    "kabul": Catchment("kabul", 67_340, (1000, 2000, 3000, 4000, 5000)),
    "jhelum": Catchment("jhelum", 33_490, (700, 1500, 2300, 3100, 3900)),
}


def catchment_weather(daily: pd.DataFrame, elevations_m: dict[str, float], catchment: str) -> pd.DataFrame:
    """Daily mean temperature at sea level and mean precipitation of one catchment's points."""
    points = daily[daily["catchment"] == catchment].copy()
    points["sea_level_c"] = points["temperature_c"] - LAPSE_C_PER_KM * points["point"].map(elevations_m) / 1000
    weather = points.groupby("date")[["sea_level_c", "rain_mm"]].mean()
    weather.index = pd.to_datetime(weather.index)
    return weather.asfreq("D").interpolate(limit=3).rename(columns={"rain_mm": "precip_mm"})


def initial_state(runs: int, bands: int) -> dict[str, np.ndarray]:
    return {"snow": np.zeros((runs, bands)), "soil": np.full((runs, bands), 50.0),
            "fast": np.zeros(runs), "slow": np.full(runs, 20.0)}


def simulate(sea_level_c: np.ndarray, precip_mm: np.ndarray, parameters: np.ndarray, catchment: Catchment,
             state: dict | None = None, keep_states: bool = False):
    """Run the model. Weather arrays are (days, runs) or (days, 1); `parameters` is (runs, 9) in PARAMETER_BOUNDS order.

    Returns runoff in mm/day as (days, runs), the final state, and (with `keep_states`) the state after every day."""
    runs = parameters.shape[0]
    elevations = np.asarray(catchment.band_elevations_m)
    band_offset_c = LAPSE_C_PER_KM * elevations / 1000
    glacier = (elevations >= GLACIER_ELEVATION_M).astype(float)
    tt, cfmax, cfglac, pcorr, fc, beta, perc, k1, k2 = (parameters[:, i:i + 1] for i in range(9))
    s = {key: value.copy() for key, value in (state or initial_state(runs, len(elevations))).items()}
    runoff, saved = np.empty((len(sea_level_c), runs)), []
    for day in range(len(sea_level_c)):
        temperature = sea_level_c[day][:, None] + band_offset_c if sea_level_c.ndim > 1 else sea_level_c[day] + band_offset_c
        precip = (precip_mm[day][:, None] if precip_mm.ndim > 1 else precip_mm[day]) * pcorr
        warm = np.maximum(temperature - tt, 0.0)
        is_snow = temperature < tt
        s["snow"] = s["snow"] + np.where(is_snow, precip, 0.0)
        melt = np.minimum(s["snow"], cfmax * warm)
        s["snow"] = np.minimum(s["snow"] - melt, SNOW_CAP_MM)
        ice_melt = glacier * (s["snow"] < 1.0) * cfglac * warm
        water = np.where(is_snow, 0.0, precip) + melt + ice_melt
        recharge = water * np.clip(s["soil"] / fc, 0.0, 1.0) ** beta
        s["soil"] = s["soil"] + water - recharge
        s["soil"] = s["soil"] - np.minimum(s["soil"], ET_MM_PER_C * np.maximum(temperature, 0.0) * s["soil"] / fc)
        overflow = np.maximum(s["soil"] - fc, 0.0)
        s["soil"] = s["soil"] - overflow
        s["fast"] = s["fast"] + (recharge + overflow).mean(axis=1)
        down = np.minimum(perc[:, 0], s["fast"])
        s["fast"], s["slow"] = s["fast"] - down, s["slow"] + down
        out_fast, out_slow = k1[:, 0] * s["fast"], k2[:, 0] * s["slow"]
        s["fast"], s["slow"] = s["fast"] - out_fast, s["slow"] - out_slow
        runoff[day] = out_fast + out_slow
        if keep_states:
            saved.append({key: value.copy() for key, value in s.items()})
    return runoff, s, saved


def kge(simulated: np.ndarray, observed: np.ndarray) -> np.ndarray:
    """Kling-Gupta efficiency of each column of `simulated` (days, runs) against `observed` (days,)."""
    r = np.array([np.corrcoef(column, observed)[0, 1] for column in simulated.T])
    alpha = simulated.std(axis=0) / observed.std()
    bias = simulated.mean(axis=0) / observed.mean()
    return 1 - np.sqrt((r - 1) ** 2 + (alpha - 1) ** 2 + (bias - 1) ** 2)


def calibrate(weather: pd.DataFrame, observed_cfs: pd.Series, catchment: Catchment, seed: int = 0) -> tuple[np.ndarray, float]:
    """Parameters with the best KGE on the observed days (all of which must lie inside `weather`)."""
    days = weather.index.get_indexer(observed_cfs.index)
    temperature, precip = weather["sea_level_c"].to_numpy(), weather["precip_mm"].to_numpy()
    observed = observed_cfs.to_numpy()

    def loss(x: np.ndarray) -> np.ndarray:            # x is (9, population)
        runoff, _, _ = simulate(temperature[: days.max() + 1], precip[: days.max() + 1], x.T, catchment)
        return -kge(runoff[days] * catchment.area_km2 * CFS_PER_MM_KM2, observed)

    result = differential_evolution(loss, list(PARAMETER_BOUNDS.values()), vectorized=True, updating="deferred",
                                    popsize=15, maxiter=60, seed=seed, polish=False, tol=1e-4)
    return result.x, -result.fun


def esp_log_change(weather: pd.DataFrame, parameters: np.ndarray, catchment: Catchment, issue_days: pd.DatetimeIndex,
                   leads: tuple[int, ...], first_member_year: int = 2000) -> pd.DataFrame:
    """Ensemble median of log(simulated flow on the target day / on the day before the issue day), per issue day and lead.

    The state comes from the run on real weather up to T-5. From T-4 the model runs once per earlier year's weather of
    the same calendar days (years from `first_member_year` up to the year before the issue day)."""
    _, _, states = simulate(weather["sea_level_c"].to_numpy(), weather["precip_mm"].to_numpy(), parameters[None, :],
                            catchment, keep_states=True)
    steps = 4 + max(leads)                             # days T-4 .. T+max(lead)-1
    rows, starts, members, owner = [], [], [], []
    for n, day in enumerate(issue_days):
        for year in range(first_member_year, day.year):
            start = day - pd.Timedelta(days=4) - pd.DateOffset(years=day.year - year)
            if start < weather.index[0]:
                continue                               # this year's weather starts too late for this window
            starts.append(weather.index.get_loc(day - pd.Timedelta(days=5)))
            members.append(weather.index.get_loc(start))
            owner.append(n)
    starts, members, owner = np.array(starts), np.array(members), np.array(owner)
    state = {key: np.stack([states[i][key][0] for i in starts]) for key in states[0]}
    window = members[:, None] + np.arange(steps)
    temperature = weather["sea_level_c"].to_numpy()[window].T
    precip = weather["precip_mm"].to_numpy()[window].T
    runoff, _, _ = simulate(temperature, precip, np.repeat(parameters[None, :], len(members), axis=0), catchment, state)
    for lead in leads:
        ratio = pd.Series(np.log(runoff[3 + lead] + 1e-6) - np.log(runoff[3] + 1e-6)).groupby(owner).median()
        rows.append(pd.DataFrame({"issue_day": issue_days[ratio.index], "lead": lead, "hbv_change": ratio.to_numpy()}))
    return pd.concat(rows, ignore_index=True)
