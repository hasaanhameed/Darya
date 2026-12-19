"""A probabilistic head for the E2 hybrid network: a mixture of asymmetric Laplace distributions (CMAL, E6).

CMAL is the head Klotz et al. (2022) found best calibrated. For every target series and lead the network
predicts K = 3 components, each with a location, a scale, an asymmetry (tau) and a mixture weight. The
distribution is over the standardised log change from the last known flow, exactly like the E2 hybrid:
the E1 ridge forecast is added to every component's location, so the network starts as "ridge with a
spread" and only learns the correction and the spread (ADR-039).

Training minimises the negative log-likelihood. Quantiles come from inverting the mixture CDF numerically.
"""

import numpy as np
import torch
from torch import nn

from app.forecast import folds
from app.forecast.neural_models import ForecastNet, NetConfig
from app.forecast.neural_training import prepare_inputs, target_std
from app.forecast.sequence_data import Scaler, SequenceData
from app.forecast.targets import TARGETS

N_COMPONENTS = 3
N_PARAMETERS = 4            # location, scale, asymmetry, weight logit
MIN_SCALE = 0.05            # in standardised units: stops a component collapsing onto a constant release
MIN_TAU = 0.02
# Quantile levels kept for every probabilistic forecast. The outer levels matter for P(flow >= threshold).
QUANTILE_LEVELS = np.array([0.001, 0.005, 0.01, 0.025, *np.round(np.arange(0.05, 0.951, 0.05), 3), 0.975, 0.99, 0.995, 0.999])


class CmalNet(ForecastNet):
    """ForecastNet whose heads output CMAL parameters: [batch, series, 3 leads * K * 4]."""

    def __init__(self, config: NetConfig, channels: list[str]):
        super().__init__(config, channels)
        head_input = config.hidden
        outputs = 3 * N_COMPONENTS * N_PARAMETERS
        self.heads = nn.ModuleList([nn.Sequential(nn.Linear(head_input, config.hidden), nn.ReLU(),
                                                  nn.Linear(config.hidden, outputs)) for _ in TARGETS])
        starting_bias = torch.zeros(3, N_COMPONENTS, N_PARAMETERS)
        starting_bias[:, :, 2] = torch.tensor([-1.0, 0.0, 1.0])   # different asymmetries, so the components differ
        for head in self.heads:
            nn.init.zeros_(head[-1].weight)
            head[-1].bias.data = starting_bias.flatten().clone()


def split_parameters(raw: torch.Tensor):
    """Raw head output [B, S, 3*K*4] -> location, scale, tau, log weight, each [B, S, 3, K] (standardised units)."""
    raw = raw.reshape(*raw.shape[:2], 3, N_COMPONENTS, N_PARAMETERS)
    location = raw[..., 0]
    scale = nn.functional.softplus(raw[..., 1]) + MIN_SCALE
    tau = MIN_TAU + (1 - 2 * MIN_TAU) * torch.sigmoid(raw[..., 2])
    log_weight = torch.log_softmax(raw[..., 3], dim=-1)
    return location, scale, tau, log_weight


def mixture_nll(target, mask, location, scale, tau, log_weight) -> torch.Tensor:
    """Mean negative log-likelihood of the observed standardised changes (target, mask: [B, S, 3])."""
    error = target[..., None] - location
    pinball = error * (tau - (error < 0).float())
    log_density = torch.log(tau) + torch.log(1 - tau) - torch.log(scale) - pinball / scale
    log_mixture = torch.logsumexp(log_weight + log_density, dim=-1)
    return -(log_mixture * mask).sum() / mask.sum().clamp(min=1)


def mixture_cdf(y, location, scale, tau, weight):
    """CDF of the mixture at y. Parameters have a last axis of components; y has one axis fewer."""
    error = y[..., None] - location
    below = tau * np.exp((1 - tau) * np.minimum(error, 0) / scale)
    above = 1 - (1 - tau) * np.exp(-tau * np.maximum(error, 0) / scale)
    return (weight * np.where(error <= 0, below, above)).sum(axis=-1)


def mixture_quantiles(levels, location, scale, tau, weight, iterations: int = 50) -> np.ndarray:
    """Invert the mixture CDF by bisection. Parameters [N, K] -> quantiles [N, len(levels)]."""
    low = (location - 12 * scale / (1 - tau)).min(axis=-1)[:, None] * np.ones(len(levels))
    high = (location + 12 * scale / tau).max(axis=-1)[:, None] * np.ones(len(levels))
    levels = np.asarray(levels)[None, :]
    for _ in range(iterations):
        middle = (low + high) / 2
        cdf = np.stack([mixture_cdf(middle[:, j], location, scale, tau, weight) for j in range(middle.shape[1])], axis=1)
        too_high = cdf > levels
        high = np.where(too_high, middle, high)
        low = np.where(too_high, low, middle)
    return (low + high) / 2


def train_cmal(data: SequenceData, config: NetConfig, train_rows: np.ndarray, seed: int, epochs: int,
               offsets: np.ndarray, validation_rows: np.ndarray | None = None):
    """Fit the CMAL network by negative log-likelihood. Returns (net, scaler, delta_std, validation NLL per epoch)."""
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed)
    scaler = Scaler().fit(data, train_rows)
    delta_std = target_std(data, train_rows)
    values, known, seasonal = prepare_inputs(config, data, scaler, train_rows)
    standardised = data.delta[train_rows] / delta_std
    mask = torch.tensor(np.isfinite(standardised).astype(np.float32))
    target = torch.tensor(np.nan_to_num(standardised).astype(np.float32))
    offset_std = torch.tensor(offsets / delta_std)
    net = CmalNet(config, data.channels)
    optimiser = torch.optim.Adam(net.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    validation = None
    if validation_rows is not None:
        validation_inputs = prepare_inputs(config, data, scaler, validation_rows)
        validation_standardised = data.delta[validation_rows] / delta_std
        validation = (*validation_inputs, torch.tensor(np.nan_to_num(validation_standardised).astype(np.float32)),
                      torch.tensor(np.isfinite(validation_standardised).astype(np.float32)))
    curve = []
    for _ in range(epochs):
        net.train()
        order = torch.randperm(len(values), generator=generator)
        for start in range(0, len(order), config.batch_size):
            batch = order[start:start + config.batch_size]
            location, scale, tau, log_weight = split_parameters(net(values[batch], known[batch], seasonal[batch]))
            location = location + offset_std[train_rows][batch][..., None]
            loss = mixture_nll(target[batch], mask[batch], location, scale, tau, log_weight)
            optimiser.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            optimiser.step()
        if validation is not None:
            net.eval()
            with torch.no_grad():
                location, scale, tau, log_weight = split_parameters(net(*validation[:3]))
                location = location + torch.tensor(offsets[validation_rows] / delta_std)[..., None]
                curve.append(float(mixture_nll(validation[3], validation[4], location, scale, tau, log_weight)))
    return net, scaler, delta_std, curve


def predict_cmal(net: CmalNet, data: SequenceData, config: NetConfig, scaler: Scaler, delta_std: np.ndarray,
                 rows: np.ndarray, offsets: np.ndarray) -> dict[str, np.ndarray]:
    """CMAL parameters in natural log-change units, each [rows, S, 3, K]. Weights sum to 1 over K."""
    values, known, seasonal = prepare_inputs(config, data, scaler, rows)
    net.eval()
    with torch.no_grad():
        location, scale, tau, log_weight = split_parameters(net(values, known, seasonal))
    spread = delta_std[None, :, :, None]
    return {"location": (location.numpy() + offsets[rows][..., None] / delta_std[None, :, :, None]) * spread,
            "scale": scale.numpy() * spread, "tau": tau.numpy(), "weight": log_weight.exp().numpy()}


def pool_components(parameter_sets: list[dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
    """Equal-weight mixture of several CMAL forecasts (a seed ensemble): components are concatenated."""
    count = len(parameter_sets)
    pooled = {name: np.concatenate([p[name] for p in parameter_sets], axis=-1) for name in ("location", "scale", "tau")}
    pooled["weight"] = np.concatenate([p["weight"] / count for p in parameter_sets], axis=-1)
    return pooled


def parameter_quantiles(parameters: dict[str, np.ndarray], levels=QUANTILE_LEVELS) -> np.ndarray:
    """Quantiles of the log change, [rows, S, 3, len(levels)]."""
    shape = parameters["location"].shape[:-1]
    flat = {name: array.reshape(-1, array.shape[-1]) for name, array in parameters.items()}
    quantiles = mixture_quantiles(levels, flat["location"], flat["scale"], flat["tau"], flat["weight"])
    return quantiles.reshape(*shape, len(levels))
