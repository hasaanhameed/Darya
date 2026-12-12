"""E8: a regulation-aware routing network for the measured part of the Indus (plan E8, ADR-041).

The model follows the river instead of a generic graph. Forecasts are made in topological order:

1. Dams (Tarbela, Mangla, Warsak) have a mass-balance node. A boundary inflow forecast (own history, rain,
   season) feeds an *operator policy*: the release is a learned blend of "pass the inflow through" and "hold the last
   release", release = g * inflow + (1 - g) * last release, where the gate g depends on the inflow to
   release ratio, the reservoir level and the season.
2. River edges (Tarbela and Warsak -> Jinnah, Jinnah -> Chashma) are routing kernels over the last three days
   and the forecast days. A kernel is a learned non-negative weighting of lags times a retained fraction, so the water
   lost on the way (a withdrawal sink) is explicit and cannot go below zero or above the inflow.
3. A *lateral inflow* between gauges is a non-negative function of local rain (the Kabul and Soan side of Jinnah,
   the land above Chashma).
4. An error-correction term carries the last unexplained difference forward, and a small *neural residual*
   (a log-scale correction, zero at the start) can lift the forecast above what the physics gives.

Everything is differentiable and has a few hundred parameters.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import torch
from torch import nn

from app.forecast import folds
from app.forecast.panel import AsOfView
from app.forecast.sequence_data import usable_issue_days
from app.forecast.targets import TARGETS

LAGS = 3
LEADS = 3
SCALE_CFS = 1.0e5
DAMS = ["tarbela", "mangla", "warsak"]
SERIES_ORDER = [target.key for target in TARGETS]


@dataclass(frozen=True)
class RoutingConfig:
    operator: str = "learned"        # learned | passthrough (gate fixed at 1) | hold (gate fixed at 0) | oracle
    lateral: bool = True
    residual: bool = True
    error_correction: bool = True
    steps: int = 400
    learning_rate: float = 0.03
    weight_decay: float = 1e-3
    test_operator: str | None = None  # a different operator rule at test time (E8 ablation iv uses "oracle")
    gate_penalty: float = 0.0         # L2 penalty on the operator-gate weights: large values keep the dam in its starting mode
    gate_bias: float = -2.0           # starting gate: negative means the dam starts in 'hold the last release' mode
    error_start: float = 2.0          # starting carry-over of the last unexplained difference, sigmoid(x)
    scale_inputs: float = 1.0         # E8/E9 what-if: multiply all upstream flow inputs by this at test time


def ffilled_lags(view: AsOfView, node: str, days: pd.DatetimeIndex) -> np.ndarray:
    """Flows at lags 1..3 as [T, 3] cfs, an empty lag taking the next older one (never a future value)."""
    columns = [view.lagged(k)[node].reindex(days).to_numpy() for k in range(1, LAGS + 1)]
    array = np.stack(columns, axis=1)
    for k in range(LAGS - 2, -1, -1):  # fill lag k from lag k+1
        array[:, k] = np.where(np.isnan(array[:, k]), array[:, k + 1], array[:, k])
    return array


def rain_feature(views, variable: str, node: str, days: pd.DatetimeIndex) -> np.ndarray:
    """log1p of the rain over lags 2-4 (known at the issue time), [T]."""
    total = sum(views[variable].lagged(k)[node].reindex(days).fillna(0).to_numpy() for k in (2, 3, 4))
    return np.log1p(total)


@dataclass
class RoutingData:
    dates: pd.DatetimeIndex
    flows: dict[str, np.ndarray]       # "<node>_<out|in>" -> [T, 3] cfs, lag 1 first
    level_z: dict[str, np.ndarray]     # per dam, [T, 2] raw level at lags 1 and 2 (ft)
    rain: dict[str, np.ndarray]        # feature name -> [T]
    seasonal: np.ndarray               # [T, 2]
    obs_cfs: np.ndarray                # [T, S, 3] (NaN where unobserved)
    oracle_out: dict[str, np.ndarray]  # dam -> [T, 3] observed releases for days T..T+2 (ORACLE; used only by E8 ablations)


def build_routing_data(views: dict[str, AsOfView], with_oracle: bool = True) -> RoutingData:
    days = usable_issue_days(views)
    flows, levels, rain, oracle = {}, {}, {}, {}
    for node in ("tarbela", "warsak", "mangla", "jinnah", "chashma", "ghazi_barotha"):
        flows[f"{node}_out"] = ffilled_lags(views["outflow_cfs"], node, days)
    for node in ("tarbela", "warsak", "mangla"):
        flows[f"{node}_in"] = ffilled_lags(views["inflow_cfs"], node, days)
    for node in ("tarbela", "mangla"):
        levels[node] = np.stack([views["level_ft"].lagged(k)[node].reindex(days).to_numpy() for k in (1, 2)], axis=1)
    for node in DAMS:
        rain[f"{node}_catchment"] = rain_feature(views, "catchment_rainfall_mm", node, days)
    for node in ("jinnah", "chashma", "nowshera"):
        rain[f"{node}_local"] = rain_feature(views, "local_rainfall_mm", node, days)
    doy = days.dayofyear.to_numpy()
    seasonal = np.stack([np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)], axis=1)
    obs = np.full((len(days), len(TARGETS), LEADS), np.nan)
    for number, target in enumerate(TARGETS):
        for lead in range(LEADS):
            obs[:, number, lead] = views[target.variable].observed[target.node_id].shift(-lead).reindex(days).to_numpy()
    for node in DAMS:
        oracle[node] = np.stack([views["outflow_cfs"].observed[node].shift(-lead).reindex(days).to_numpy()
                                 for lead in range(LEADS)], axis=1) if with_oracle else None
    return RoutingData(days, flows, levels, rain, seasonal, obs, oracle)


class DamNode(nn.Module):
    """Boundary inflow forecast plus operator policy for one reservoir."""

    def __init__(self, uses_level: bool, gate_bias: float):
        super().__init__()
        self.uses_level = uses_level
        self.inflow_head = nn.Linear(5, LEADS)
        nn.init.zeros_(self.inflow_head.weight)
        nn.init.zeros_(self.inflow_head.bias)
        self.gate = nn.Linear(5, LEADS)
        nn.init.zeros_(self.gate.weight)
        nn.init.constant_(self.gate.bias, gate_bias)

    def forward(self, inflow, outflow, rain, level, seasonal, operator: str, oracle_out=None):
        """inflow, outflow: [B, 3] cfs/SCALE at lags 1..3. Returns (inflow forecast [B,3], release forecast [B,3])."""
        in_last, out_last = inflow[:, 0:1], outflow[:, 0:1]
        trend = torch.log((inflow[:, 0] + 1e-3) / (inflow[:, 1] + 1e-3))[:, None]
        features = torch.cat([trend, rain[:, None], level[:, None], seasonal], dim=1)
        inflow_forecast = in_last * torch.exp(torch.clamp(self.inflow_head(features), -1.5, 1.5))
        if operator == "oracle":
            return inflow_forecast, oracle_out
        if operator == "passthrough":
            gate = torch.ones_like(inflow_forecast)
        elif operator == "hold":
            gate = torch.zeros_like(inflow_forecast)
        else:
            ratio = torch.log((inflow_forecast + 1e-3) / (out_last + 1e-3)).clamp(-3, 3)
            gate = torch.sigmoid(self.gate(torch.cat([ratio[:, :1], level[:, None], seasonal, trend], dim=1)))
        return inflow_forecast, gate * inflow_forecast + (1 - gate) * out_last


class RoutingEdge(nn.Module):
    """Learned routing kernel over the last four days of an upstream flow, with an explicit retained fraction."""

    def __init__(self):
        super().__init__()
        self.shape = nn.Parameter(torch.tensor([1.0, 0.5, 0.0, -0.5]))
        self.retained = nn.Parameter(torch.tensor(2.0))   # sigmoid(2) = 0.88 of the water arrives

    def kernel(self) -> torch.Tensor:
        return torch.sigmoid(self.retained) * torch.softmax(self.shape, dim=0)

    def forward(self, series: torch.Tensor) -> torch.Tensor:
        """series [B, 6] = days T-3..T-1 then forecast days T..T+2. Returns routed flow for target days T..T+2 [B, 3] and
        for day T-1 [B, 1] (used by the error correction)."""
        kernel = self.kernel()
        routed = torch.stack([sum(kernel[j] * series[:, 3 + lead - j] for j in range(4)) for lead in range(LEADS)], dim=1)
        known = sum(kernel[j] * series[:, 2 - j] for j in range(3))[:, None]
        return routed, known


class RoutingNet(nn.Module):
    def __init__(self, config: RoutingConfig):
        super().__init__()
        self.config = config
        self.dams = nn.ModuleDict({"tarbela": DamNode(True, config.gate_bias), "mangla": DamNode(True, config.gate_bias),
                                    "warsak": DamNode(False, config.gate_bias)})
        self.edges = nn.ModuleDict({"tarbela_jinnah": RoutingEdge(), "warsak_jinnah": RoutingEdge(),
                                    "jinnah_chashma": RoutingEdge()})
        self.lateral = nn.ModuleDict({"jinnah": nn.Linear(2, 1), "chashma": nn.Linear(2, 1)})
        for layer in self.lateral.values():
            nn.init.zeros_(layer.weight)
            nn.init.constant_(layer.bias, -3.0)
        self.error_decay = nn.Parameter(torch.full((2, LEADS), config.error_start))
        self.residual = nn.Linear(8 + 2 * len(TARGETS), len(TARGETS) * LEADS)
        nn.init.zeros_(self.residual.weight)
        nn.init.zeros_(self.residual.bias)

    @staticmethod
    def recent_trends(batch: dict[str, torch.Tensor]) -> torch.Tensor:
        """Log change between lags 1-2 and 2-3 of every target series' own flow, [B, 2 * S]."""
        parts = []
        for target in TARGETS:
            lags = batch[f"{target.node_id}_{'out' if target.variable == 'outflow_cfs' else 'in'}"]
            parts += [torch.log((lags[:, 0:1] + 1e-3) / (lags[:, 1:2] + 1e-3)), torch.log((lags[:, 1:2] + 1e-3) / (lags[:, 2:3] + 1e-3))]
        return torch.cat(parts, dim=1)

    def forward(self, batch: dict[str, torch.Tensor], operator: str) -> torch.Tensor:
        """Forecast flows [B, S, 3] in cfs / SCALE, series in SERIES_ORDER."""
        scale = self.config.scale_inputs
        in_forecast, out_forecast = {}, {}
        for node, dam in self.dams.items():
            level = batch.get(f"{node}_level", torch.zeros_like(batch["seasonal"][:, 0]))
            in_forecast[node], out_forecast[node] = dam(
                batch[f"{node}_in"], batch[f"{node}_out"], batch[f"{node}_rain"], level, batch["seasonal"], operator,
                batch.get(f"{node}_oracle"))
        routed_inputs = {"tarbela": scale * batch["tarbela_out"], "warsak": scale * batch["warsak_out"]}

        def stitched(node: str, past: torch.Tensor, future: torch.Tensor) -> torch.Tensor:
            return torch.cat([past.flip(1), future], dim=1)   # days T-3..T-1 then T..T+2

        sources = {n: stitched(n, routed_inputs[n], scale * out_forecast[n]) for n in ("tarbela", "warsak")}
        use_lateral = self.config.lateral
        jinnah_parts, jinnah_known = [], []
        for node in ("tarbela", "warsak"):
            routed, known = self.edges[f"{node}_jinnah"](sources[node])
            jinnah_parts.append(routed)
            jinnah_known.append(known)
        lateral_j = torch.zeros(len(batch["seasonal"]), 1)
        if use_lateral:
            features = torch.stack([batch["nowshera_local"], batch["jinnah_local"]], dim=1)
            lateral_j = nn.functional.softplus(self.lateral["jinnah"](features)) * 0.3
        jinnah = sum(jinnah_parts) + lateral_j
        known_j = sum(jinnah_known) + lateral_j
        if self.config.error_correction:
            error = batch["jinnah_out"][:, 0:1] - known_j
            jinnah = jinnah + torch.sigmoid(self.error_decay[0]) * error
        sources_j = stitched("jinnah", batch["jinnah_out"], jinnah)
        routed_c, known_c = self.edges["jinnah_chashma"](sources_j)
        lateral_c = torch.zeros_like(lateral_j)
        if use_lateral:
            features = torch.stack([batch["jinnah_local"], batch["chashma_local"]], dim=1)
            lateral_c = nn.functional.softplus(self.lateral["chashma"](features)) * 0.3
        chashma = routed_c + lateral_c
        if self.config.error_correction:
            error = batch["chashma_out"][:, 0:1] - (known_c + lateral_c)
            chashma = chashma + torch.sigmoid(self.error_decay[1]) * error
        by_series = {"tarbela_outflow": out_forecast["tarbela"], "warsak_outflow": out_forecast["warsak"],
                     "mangla_outflow": out_forecast["mangla"], "tarbela_inflow": in_forecast["tarbela"],
                     "mangla_inflow": in_forecast["mangla"], "jinnah_outflow": jinnah, "chashma_outflow": chashma}
        forecast = torch.stack([by_series[key] for key in SERIES_ORDER], dim=1)
        forecast = torch.clamp(forecast, min=1e-4)
        if self.config.residual:
            features = torch.cat([batch["seasonal"], batch["tarbela_rain"][:, None], batch["mangla_rain"][:, None],
                                  batch["warsak_rain"][:, None], batch["jinnah_local"][:, None],
                                  batch["chashma_local"][:, None], batch["tarbela_level"][:, None],
                                  self.recent_trends(batch)], dim=1)
            correction = 0.3 * torch.tanh(self.residual(features)).reshape(-1, len(TARGETS), LEADS)
            forecast = forecast * torch.exp(correction)
        return forecast


def make_batch(data: RoutingData, rows: np.ndarray, level_stats: dict, scale_inputs: float = 1.0) -> dict[str, torch.Tensor]:
    """Tensors for `rows`; flows are cfs / SCALE, levels are z-scored with training statistics."""
    def tensor(array):
        return torch.tensor(np.nan_to_num(array[rows]) / SCALE_CFS, dtype=torch.float32)
    batch = {key: tensor(value) for key, value in data.flows.items()}
    for node in DAMS:
        batch[f"{node}_rain"] = torch.tensor(data.rain[f"{node}_catchment"][rows], dtype=torch.float32)
        if data.oracle_out[node] is not None:
            batch[f"{node}_oracle"] = tensor(data.oracle_out[node])
    for node, values in data.level_z.items():
        mean, std = level_stats[node]
        batch[f"{node}_level"] = torch.tensor(np.nan_to_num((values[rows, 0] - mean) / std), dtype=torch.float32)
    for name in ("jinnah_local", "chashma_local", "nowshera_local"):
        batch[name] = torch.tensor(data.rain[name][rows], dtype=torch.float32)
    batch["seasonal"] = torch.tensor(data.seasonal[rows], dtype=torch.float32)
    return batch


def level_statistics(data: RoutingData, rows: np.ndarray) -> dict:
    return {node: (float(np.nanmean(values[rows, 0])), float(np.nanstd(values[rows, 0]) or 1.0))
            for node, values in data.level_z.items()}


def log_loss(forecast: torch.Tensor, observed: np.ndarray) -> torch.Tensor:
    target = torch.tensor(np.nan_to_num(observed, nan=0.0) / SCALE_CFS, dtype=torch.float32)
    mask = torch.tensor(np.isfinite(observed), dtype=torch.float32)
    error = torch.log1p(forecast * SCALE_CFS / 1000) - torch.log1p(target * SCALE_CFS / 1000)
    return (error ** 2 * mask).sum() / mask.sum().clamp(min=1)


def fit_network(data: RoutingData, config: RoutingConfig, held_out_years: list[int], seed: int = 0):
    """Train on every year except `held_out_years` (30-day purge). Returns (net, level statistics)."""
    torch.manual_seed(seed)
    train_days = folds.train_dates(data.dates, held_out_years)
    train_rows = data.dates.get_indexer(train_days)
    train_rows = train_rows[np.isfinite(data.obs_cfs[train_rows]).any(axis=(1, 2))]
    stats = level_statistics(data, train_rows)
    net = RoutingNet(config)
    optimiser = torch.optim.Adam(net.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    train_batch = make_batch(data, train_rows, stats)
    for _ in range(config.steps):
        optimiser.zero_grad()
        loss = log_loss(net(train_batch, config.operator), data.obs_cfs[train_rows])
        loss = loss + config.gate_penalty * sum((dam.gate.weight ** 2).sum() for dam in net.dams.values())
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        optimiser.step()
    return net, stats


def forecast_with(net: RoutingNet, data: RoutingData, stats: dict, rows: np.ndarray, operator: str) -> np.ndarray:
    """Forecast flows [rows, S, 3] in cfs."""
    with torch.no_grad():
        return net(make_batch(data, rows, stats), operator).numpy() * SCALE_CFS


def forecast_frame_from(data: RoutingData, rows: np.ndarray, forecast: np.ndarray, test_year: int, seed: int) -> pd.DataFrame:
    parts = []
    for number, target in enumerate(TARGETS):
        base_all = data.flows[f"{target.node_id}_{'out' if target.variable == 'outflow_cfs' else 'in'}"][rows, 0]
        for lead in range(LEADS):
            obs = data.obs_cfs[rows, number, lead]
            keep = np.isfinite(obs) & np.isfinite(base_all)
            parts.append(pd.DataFrame({
                "date": data.dates[rows][keep] + pd.Timedelta(days=lead), "series": target.key, "lead": lead + 1,
                "fold_year": test_year, "obs": obs[keep], "base": base_all[keep], "pred": forecast[keep, number, lead],
                "seed": seed}))
    return pd.concat(parts, ignore_index=True)


def fit_and_predict(data: RoutingData, config: RoutingConfig, test_year: int, seed: int,
                    held_out_extra: tuple = ()) -> pd.DataFrame:
    """Train on the other years and forecast the test year. Returns the standard forecast frame."""
    net, stats = fit_network(data, config, [test_year, *held_out_extra], seed)
    test_rows = data.dates.get_indexer(data.dates[data.dates.year == test_year])
    forecast = forecast_with(net, data, stats, test_rows, config.test_operator or config.operator)
    return forecast_frame_from(data, test_rows, forecast, test_year, seed)


def interpretable_parameters(net: RoutingNet) -> dict:
    """Retained fractions and kernels per edge, for the report."""
    return {name: {"retained": float(torch.sigmoid(edge.retained)), "kernel_by_lag_days": edge.kernel().tolist()}
            for name, edge in net.edges.items()}
