"""The statistical methods, checked against independent computations and known answers."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from sisagua_ecoli.config import PRIMARY_MODEL
from sisagua_ecoli.stats import clopper_pearson, exact_rate_ratio, fit_poisson, mantel_haenszel, rate_ratios


@pytest.mark.parametrize(("k", "n"), [(0, 20), (1, 20), (7, 20), (20, 20), (16, 120_000)])
def test_clopper_pearson_equals_scipy(k, n):
    expected = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="exact")
    assert clopper_pearson(k, n) == pytest.approx((expected.low, expected.high), rel=1e-9, abs=1e-12)


def test_exact_rate_ratio_point_estimate():
    e = exact_rate_ratio(30, 10_000, 40, 40_000)
    assert e.rr == pytest.approx(3.0)
    assert e.lo < 3.0 < e.hi
    assert e.p < 1e-4


def test_exact_rate_ratio_is_symmetric():
    """Swapping the two groups inverts the ratio and its interval and keeps the p value."""
    e = exact_rate_ratio(12, 5_000, 30, 20_000)
    swapped = exact_rate_ratio(30, 20_000, 12, 5_000)
    assert swapped.rr == pytest.approx(1 / e.rr)
    assert (swapped.lo, swapped.hi) == pytest.approx((1 / e.hi, 1 / e.lo), rel=1e-9)
    assert swapped.p == pytest.approx(e.p, rel=1e-9)


def test_exact_rate_ratio_of_equal_rates():
    e = exact_rate_ratio(10, 1_000, 20, 2_000)
    assert e.rr == pytest.approx(1.0)
    assert e.lo < 1.0 < e.hi
    assert e.p == pytest.approx(1.0)


def test_mantel_haenszel_of_one_stratum_is_the_crude_ratio():
    strata = pd.DataFrame({"a": [9], "N1": [300], "b": [20], "N0": [4_000]})
    e = mantel_haenszel(strata)
    assert e.rr == pytest.approx((9 / 300) / (20 / 4_000))
    assert e.lo < e.rr < e.hi


def test_mantel_haenszel_recovers_a_common_ratio():
    """Strata of different sizes and rates, with the same ratio of 4, give 4."""
    strata = pd.DataFrame({"a": [4, 40, 2], "N1": [100, 500, 10], "b": [10, 50, 25], "N0": [1_000, 2_500, 500]})
    assert mantel_haenszel(strata).rr == pytest.approx(4.0)


def simulated_panel(rate_ratio_2026: float, seed: int = 0) -> pd.DataFrame:
    """Positives per municipality and month, with municipality and month effects, a rate ratio of 1
    in 2025 and ``rate_ratio_2026`` in 2026."""
    rng = np.random.default_rng(seed)
    rows = []
    municipalities = {f"{100_000 + i}": rng.uniform(0.5, 2.0) for i in range(60)}
    for ibge, level in municipalities.items():
        for year in (2018, 2022, 2023, 2024, 2025, 2026):
            for month in range(1, 11):
                n_anal = int(rng.integers(200, 800))
                season = 1.5 if month in (1, 2, 3) else 1.0
                mean = n_anal * 0.004 * level * season * (rate_ratio_2026 if year == 2026 else 1.0)
                rows.append(dict(ibge=ibge, ano=year, mes=month, n_anal=n_anal, n_pres=int(rng.poisson(mean))))
    p = pd.DataFrame(rows)
    p["d2025"] = (p.ano == 2025).astype(int)
    p["d2026"] = (p.ano == 2026).astype(int)
    return p


def test_poisson_model_recovers_a_known_rate_ratio():
    fit, _ = fit_poisson(simulated_panel(3.0), PRIMARY_MODEL)
    e = rate_ratios(fit, ["d2025", "d2026"])
    assert e["d2026"].lo < 3.0 < e["d2026"].hi
    assert e["d2026"].rr == pytest.approx(3.0, rel=0.1)
    assert e["d2025"].lo < 1.0 < e["d2025"].hi


def test_poisson_model_drops_municipalities_without_positives():
    panel = simulated_panel(2.0)
    never = panel[panel.ibge == "100000"].assign(ibge="999999", n_pres=0)
    _, data = fit_poisson(pd.concat([panel, never]), PRIMARY_MODEL)
    assert "999999" not in set(data.ibge)
    assert set(data.ibge) == set(panel.ibge)
