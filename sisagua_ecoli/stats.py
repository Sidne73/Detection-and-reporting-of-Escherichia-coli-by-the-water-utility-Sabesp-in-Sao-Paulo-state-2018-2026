"""Statistical methods (Sec. II.C of the paper).

Every comparison is of E. coli positivity: the number of analyses with E. coli present divided
by the number of analyses. A rate ratio is the positivity of one period (or measurement)
divided by that of another.

    clopper_pearson     exact confidence interval of a proportion (Clopper and Pearson, 1934)
    exact_rate_ratio    ratio of two rates with the exact conditional interval and test
                        (Breslow and Day, 1987)
    fit_poisson         Poisson regression with fixed effects and cluster-robust standard errors
    mantel_haenszel     Mantel-Haenszel rate ratio over strata, with the variance of
                        Greenland and Robins (1985)
"""

from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

Z95 = stats.norm.ppf(0.975)


class Estimate(NamedTuple):
    """A rate ratio with its 95% confidence interval and two-sided p value."""

    rr: float
    lo: float
    hi: float
    p: float = float("nan")


def clopper_pearson(k: float, n: float, alpha: float = 0.05) -> tuple[float, float]:
    """Exact (Clopper-Pearson) confidence interval for a proportion of k successes in n trials."""
    k, n = int(k), int(n)
    lo = stats.beta.ppf(alpha / 2, k, n - k + 1) if k > 0 else 0.0
    hi = stats.beta.ppf(1 - alpha / 2, k + 1, n - k) if k < n else 1.0
    return float(lo), float(hi)


def exact_rate_ratio(x1: float, n1: float, x0: float, n0: float) -> Estimate:
    """Ratio of the rates x1/n1 and x0/n0, with the exact conditional interval and test.

    Given the total x1 + x0, x1 follows a binomial distribution with probability
    RR n1 / (RR n1 + n0); the interval is the Clopper-Pearson interval of that probability,
    transformed to the rate-ratio scale, and the test is the exact binomial test of RR = 1.
    """
    x1, x0, n1, n0 = int(x1), int(x0), float(n1), float(n0)
    p_lo, p_hi = clopper_pearson(x1, x1 + x0)

    def to_ratio(p: float) -> float:
        return (p / (1 - p)) * (n0 / n1) if p < 1 else np.inf

    rr = (x1 / n1) / (x0 / n0)
    p_value = stats.binomtest(x1, x1 + x0, n1 / (n1 + n0)).pvalue
    return Estimate(rr, to_ratio(p_lo), to_ratio(p_hi), float(p_value))


def rate_ratios(fit, terms: list[str]) -> dict[str, Estimate]:
    """Exponentiated coefficients of a fitted log-linear model, with their 95% intervals."""
    ci = fit.conf_int()
    return {t: Estimate(float(np.exp(fit.params[t])), float(np.exp(ci.loc[t, 0])),
                        float(np.exp(ci.loc[t, 1])), float(fit.pvalues[t])) for t in terms}


def drop_never_positive(df: pd.DataFrame, unit: str, y: str = "n_pres") -> pd.DataFrame:
    """Drop units without any positive.

    Such a unit says nothing about a rate ratio estimated within units: its fixed effect
    tends to minus infinity. It is dropped, as conditional Poisson regression would ignore it
    (Hausman, Hall and Griliches, 1984).
    """
    total = df.groupby(unit)[y].transform("sum")
    return df[total > 0].copy()


def fit_poisson(panel: pd.DataFrame, rhs: str, unit: str = "ibge",
                second_cluster: str | None = None):
    """Poisson regression of the positives (``n_pres``) on ``rhs``, with log(analyses) as offset.

    Standard errors are clustered by ``unit`` (Cameron and Miller, 2015), or by ``unit`` and
    ``second_cluster`` if given (two-way clustering; Cameron, Gelbach and Miller, 2011). If
    ``rhs`` has fixed effects for ``unit``, units without any positive are dropped first.

    Returns the fitted model and the data it was fitted to.
    """
    data = drop_never_positive(panel, unit) if f"C({unit})" in rhs else panel.copy()
    model = smf.glm(f"n_pres ~ {rhs}", data=data, family=sm.families.Poisson(), offset=np.log(data.n_anal))
    if second_cluster is None:
        groups = pd.factorize(data[unit])[0]
    else:
        groups = np.column_stack([pd.factorize(data[unit])[0], pd.factorize(data[second_cluster])[0]])
    return model.fit(cov_type="cluster", cov_kwds={"groups": groups}), data


def mh_components(strata: pd.DataFrame) -> pd.DataFrame:
    """Per-stratum terms of the Mantel-Haenszel rate ratio of a/N1 to b/N0.

    ``strata`` has one row per stratum with the columns a and N1 (positives and samples of the
    first measurement) and b and N0 (those of the second). Adds R and S, whose sums give the
    rate ratio, and V, whose sum gives its variance (Greenland and Robins, 1985).
    """
    total = strata.N1 + strata.N0
    return strata.assign(R=strata.a * strata.N0 / total,
                         S=strata.b * strata.N1 / total,
                         V=strata.N1 * strata.N0 * (strata.a + strata.b) / total**2)


def mantel_haenszel(strata: pd.DataFrame) -> Estimate:
    """Mantel-Haenszel rate ratio over strata, with the Greenland-Robins 95% interval."""
    k = mh_components(strata)
    r, s, v = k.R.sum(), k.S.sum(), k.V.sum()
    rr, se = r / s, np.sqrt(v / (r * s))
    return Estimate(rr, rr * np.exp(-Z95 * se), rr * np.exp(Z95 * se))
