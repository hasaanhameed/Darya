import numpy as np
import torch

from app.forecast.cmal_model import (N_COMPONENTS, mixture_cdf, mixture_nll, mixture_quantiles, pool_components,
                                     split_parameters)


def one_component(location, scale, tau):
    shape = (1, 1)
    return (np.full(shape, location), np.full(shape, scale), np.full(shape, tau), np.ones(shape))


def test_quantiles_invert_the_cdf():
    location = np.array([[-1.0, 0.5, 2.0]])
    scale = np.array([[0.4, 1.0, 0.6]])
    tau = np.array([[0.2, 0.5, 0.8]])
    weight = np.array([[0.3, 0.5, 0.2]])
    levels = np.array([0.001, 0.05, 0.5, 0.95, 0.999])
    quantiles = mixture_quantiles(levels, location, scale, tau, weight)
    back = np.array([mixture_cdf(quantiles[:, j], location, scale, tau, weight)[0] for j in range(len(levels))])
    assert np.allclose(back, levels, atol=1e-6)
    assert np.all(np.diff(quantiles[0]) > 0)


def test_asymmetric_laplace_puts_tau_of_its_mass_below_the_location():
    location, scale, tau, weight = one_component(0.0, 1.0, 0.2)
    assert abs(mixture_cdf(np.array([0.0]), location, scale, tau, weight)[0] - 0.2) < 1e-9


def test_nll_matches_the_density_and_is_smaller_near_the_centre():
    location = torch.zeros(1, 1, 3, 1)
    scale = torch.ones(1, 1, 3, 1)
    tau = torch.full((1, 1, 3, 1), 0.5)
    log_weight = torch.zeros(1, 1, 3, 1)
    mask = torch.ones(1, 1, 3)
    near = mixture_nll(torch.zeros(1, 1, 3), mask, location, scale, tau, log_weight)
    far = mixture_nll(torch.full((1, 1, 3), 3.0), mask, location, scale, tau, log_weight)
    assert abs(near.item() - (-np.log(0.5 * 0.5))) < 1e-6      # density 0.25 at the mode when tau = 0.5, scale = 1
    assert far > near


def test_masked_targets_do_not_change_the_loss():
    location = torch.zeros(1, 1, 3, 2)
    scale = torch.ones(1, 1, 3, 2)
    tau = torch.full((1, 1, 3, 2), 0.5)
    log_weight = torch.log(torch.full((1, 1, 3, 2), 0.5))
    mask = torch.tensor([[[1.0, 0.0, 1.0]]])
    first = mixture_nll(torch.tensor([[[0.1, 5.0, 0.2]]]), mask, location, scale, tau, log_weight)
    second = mixture_nll(torch.tensor([[[0.1, -9.0, 0.2]]]), mask, location, scale, tau, log_weight)
    assert torch.isclose(first, second)


def test_split_parameters_gives_valid_distributions():
    raw = torch.randn(4, 2, 3 * N_COMPONENTS * 4) * 5
    location, scale, tau, log_weight = split_parameters(raw)
    assert (scale > 0).all() and ((tau > 0) & (tau < 1)).all()
    assert torch.allclose(log_weight.exp().sum(-1), torch.ones(4, 2, 3))


def test_pooling_seeds_keeps_total_weight_one():
    one = {"location": np.zeros((2, 1, 3, 3)), "scale": np.ones((2, 1, 3, 3)), "tau": np.full((2, 1, 3, 3), 0.5),
           "weight": np.full((2, 1, 3, 3), 1 / 3)}
    pooled = pool_components([one, one, one, one, one])
    assert pooled["location"].shape[-1] == 15
    assert np.allclose(pooled["weight"].sum(-1), 1)
