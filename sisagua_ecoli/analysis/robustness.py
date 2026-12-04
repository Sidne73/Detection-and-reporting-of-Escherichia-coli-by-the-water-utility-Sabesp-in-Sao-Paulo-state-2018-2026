"""The primary estimate of the 2026 rise and its robustness (Sec. III.B, Table III and Fig. 2).

The primary model is a Poisson regression of Sabesp's positives per municipality and month on
indicators for 2025 and 2026, with calendar-month and municipality fixed effects, log(analyses)
as offset and standard errors clustered by municipality. Seventeen other specifications vary
the model, the outcome, the subset and the reference period (the paper counts 18, the primary
among them); a placebo test compares each reference year with the other three.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

from ..config import CAPITAL_IBGE, COMPLETE_YEARS, N_BOOTSTRAP, PRIMARY_MODEL, REFERENCE_YEARS, SEED, WINDOW
from ..report import Macros, claim, fmt_int, fmt_p, fmt_ratio
from ..stats import Estimate, drop_never_positive, exact_rate_ratio, fit_poisson, rate_ratios
from .annual import Annual
from .coverage import Coverage

#: Short labels of the specifications in Fig. 2 (Table III has the full ones).
SHORT_LABELS = {
    "Crude ratio, exact conditional test": "Crude ratio, exact test",
    "Poisson, calendar month only": "Poisson: month",
    "Poisson, month + municipality (primary)": "Poisson: month + municipality",
    "Primary, two-way clustered (municipality, month)": "Two-way clustered errors",
    "Negative binomial, month + municipality": "Negative binomial",
    "Crude ratio, municipality bootstrap": "Municipality bootstrap",
    "Year-level test (one observation per year)": "Year as the unit of analysis",
    r"Municipality-months with $\geq$1 positive": "Municipality-months with a positive",
    "Excluding the city of S\\~ao Paulo": "Without the city of S\\~ao Paulo",
    "Excluding the 5 municipalities with most 2026 positives": "Without the top-5 municipalities",
    "Fixed set of supply systems": "Fixed set of supply systems",
    "January--September only": "January--September",
    "Reference: all complete months, 2017--2024": "All complete months, 2017--2024",
    "Reference: all reported months, 2017--2024": "All reported months, 2017--2024",
}


@dataclass(frozen=True)
class Robustness:
    """Attributes:
        primary: the primary estimates for 2025 and 2026 (keys "d2025" and "d2026").
        table: one row per specification (Table III and Fig. 2), in groups A (statistical
            model), B (outcome and subset) and C (reference period and window).
    """

    primary: dict[str, Estimate]
    table: pd.DataFrame


def sabesp_panel(sab: pd.DataFrame, complete_months: frozenset, years: tuple, ref_years: tuple,
                 months: tuple = WINDOW, complete_only: bool = True, exclude: frozenset = frozenset(),
                 systems: set | None = None) -> pd.DataFrame:
    """Sabesp's analyses and positives per municipality and month, with indicators for 2025
    and 2026 and the year-month ``ym`` (for two-way clustering).

    Args:
        years: years to include; ref_years: those of them that form the reference.
        months: calendar months to include.
        complete_only: keep only completely reported months (Sec. II.B).
        exclude: IBGE codes of municipalities to leave out.
        systems: if given, only these supply systems.
    """
    s = sab[sab.ano.isin(years) & sab.mes.isin(months)]
    if complete_only:
        s = s[[(a, m) in complete_months for a, m in zip(s.ano, s.mes, strict=True)]]
    if systems is not None:
        s = s[s.cod_forma.isin(systems)]
    s = s[~s.ibge.isin(exclude)]
    p = s.groupby(["ibge", "ano", "mes"])[["n_anal", "n_pres"]].sum().reset_index()
    p["d2025"] = (p.ano == 2025).astype(int)
    p["d2026"] = (p.ano == 2026).astype(int)
    p = p[p.ano.isin(ref_years) | (p.d2025 == 1) | (p.d2026 == 1)].copy()
    p["ym"] = p.ano * 100 + p.mes
    return p


def run(sab: pd.DataFrame, coverage: Coverage, annual: Annual, macros: Macros, results_dir: Path) -> Robustness:
    def panel(**kwargs) -> pd.DataFrame:
        return sabesp_panel(sab, coverage.complete_months, **kwargs)

    def rr_2026(frame: pd.DataFrame, rhs: str = PRIMARY_MODEL, **kwargs) -> Estimate:
        return rate_ratios(fit_poisson(frame, rhs, **kwargs)[0], ["d2026"])["d2026"]

    specs = []

    def add(group: str, label: str, e: Estimate, note: str = "") -> None:
        short = SHORT_LABELS.get(label, label.replace("Reference: ", ""))
        specs.append(dict(group=group, label=label, short=short, rr=e.rr, lo=e.lo, hi=e.hi, p=e.p, note=note))

    # --- Primary estimate
    base = panel(years=COMPLETE_YEARS, ref_years=REFERENCE_YEARS)
    fit, fitted = fit_poisson(base, PRIMARY_MODEL)
    primary = rate_ratios(fit, ["d2025", "d2026"])
    macros.add("munisFE", fmt_int(fitted.ibge.nunique()))
    macros.add("cellsFE", fmt_int(len(fitted)))
    macros.add("cellsAll", fmt_int(len(base)))
    for key, year in (("d2026", "TwentySix"), ("d2025", "TwentyFive")):
        e = primary[key]
        macros.add(f"RR{year}", fmt_ratio(e.rr))
        macros.add(f"RR{year}Lo", fmt_ratio(e.lo))
        macros.add(f"RR{year}Hi", fmt_ratio(e.hi))
        macros.add(f"p{year}", fmt_p(e.p))

    by_year = annual.table.set_index("year")
    ref = annual.table[annual.table.year.isin(REFERENCE_YEARS)]
    pos26, anal26 = by_year.loc[2026, "positives"], by_year.loc[2026, "analyses"]
    ref_pos, ref_anal = int(ref.positives.sum()), int(ref.analyses.sum())
    e26 = primary["d2026"]
    macros.add("excessTwentySix", fmt_int(pos26 * (1 - 1 / e26.rr)))
    macros.add("excessTwentySixLo", fmt_int(pos26 * (1 - 1 / e26.lo)))
    macros.add("excessTwentySixHi", fmt_int(pos26 * (1 - 1 / e26.hi)))
    macros.add("expectedTwentySix", fmt_int(pos26 / e26.rr))

    # --- A. Statistical model
    crude = exact_rate_ratio(pos26, anal26, ref_pos, ref_anal)
    add("A", "Crude ratio, exact conditional test", crude)
    macros.add("RRcrude", fmt_ratio(crude.rr))
    macros.add("RRcrudeLo", fmt_ratio(crude.lo))
    macros.add("RRcrudeHi", fmt_ratio(crude.hi))
    macros.add("pCrude", fmt_p(crude.p))
    add("A", "Poisson, calendar month only", rr_2026(base, "d2025 + d2026 + C(mes)"))
    add("A", "Poisson, month + municipality (primary)", e26)
    two_way = rr_2026(base, second_cluster="ym")
    add("A", "Primary, two-way clustered (municipality, month)", two_way)
    macros.add("RRtwowayLo", fmt_ratio(two_way.lo))
    macros.add("RRtwowayHi", fmt_ratio(two_way.hi))

    nb, alpha = _negative_binomial(base)
    add("A", "Negative binomial, month + municipality", nb)
    macros.add("nbAlpha", f"{alpha:.2f}")

    boot_lo, boot_hi, boot_min, n_munis = _bootstrap_crude_ratio(base)
    add("A", "Crude ratio, municipality bootstrap", Estimate(crude.rr, boot_lo, boot_hi),
        note=f"{N_BOOTSTRAP:,} resamples of {n_munis} municipalities")
    macros.add("nBoot", fmt_int(N_BOOTSTRAP))
    macros.add("bootMunis", fmt_int(n_munis))
    macros.add("RRbootLo", fmt_ratio(boot_lo))
    macros.add("RRbootHi", fmt_ratio(boot_hi))
    macros.add("bootMin", fmt_ratio(boot_min))

    year_level, t, df, sd, p25 = _year_level_test(annual.table)
    add("A", "Year-level test (one observation per year)", year_level, note=f"t = {t:.2f}, {df} df")
    macros.add("ylT", f"{t:.1f}")
    macros.add("ylDF", fmt_int(df))
    macros.add("ylP", fmt_p(year_level.p))
    macros.add("ylLo", fmt_ratio(year_level.lo))
    macros.add("ylHi", fmt_ratio(year_level.hi))
    macros.add("ylRR", fmt_ratio(year_level.rr))
    macros.add("ylPTwentyFive", fmt_p(p25))
    macros.add("ylSD", f"{sd:.2f}")
    claim(primary["d2025"].lo > 1 and p25 > 0.05,
          "The rise began in 2025 (rate ratio significantly above 1), although by the year-level test 2025 "
          "alone is not distinguishable from the reference years (Sec. III.A).")
    claim(abs(crude.rr / e26.rr - 1) < 0.01,
          "The crude ratio is almost identical to the adjusted one, within 1% (Secs. III.B and IV).")

    # --- B. Outcome and subset
    events = _municipality_months_with_positive(base)
    add("B", r"Municipality-months with $\geq$1 positive", events)
    macros.add("RRevents", fmt_ratio(events.rr))
    macros.add("RReventsLo", fmt_ratio(events.lo))
    macros.add("RReventsHi", fmt_ratio(events.hi))
    macros.add("mmPosTwentySix", fmt_int(len(base[(base.d2026 == 1) & (base.n_pres > 0)])))
    ref_cells = base[(base.d2025 == 0) & (base.d2026 == 0) & (base.n_pres > 0)]
    macros.add("mmPosRefPerYear", f"{len(ref_cells) / len(REFERENCE_YEARS):.0f}")
    macros.add("munisPanel", fmt_int(base.ibge.nunique()))
    macros.add("munisDropped", fmt_int(base.ibge.nunique() - fitted.ibge.nunique()))

    cap = base[base.ibge == CAPITAL_IBGE]
    cap26, cap_ref = cap[cap.d2026 == 1], cap[(cap.d2026 == 0) & (cap.d2025 == 0)]
    macros.add("capPosTwentySix", fmt_int(cap26.n_pres.sum()))
    macros.add("capAnalTwentySix", fmt_int(cap26.n_anal.sum()))
    macros.add("capPosRef", fmt_int(cap_ref.n_pres.sum()))
    macros.add("capAnalRef", fmt_int(cap_ref.n_anal.sum()))
    no_capital = rr_2026(panel(years=COMPLETE_YEARS, ref_years=REFERENCE_YEARS, exclude={CAPITAL_IBGE}))
    macros.add("RRnoCap", fmt_ratio(no_capital.rr))
    macros.add("RRnoCapLo", fmt_ratio(no_capital.lo))
    macros.add("RRnoCapHi", fmt_ratio(no_capital.hi))
    add("B", "Excluding the city of S\\~ao Paulo", no_capital)

    top5 = base[base.d2026 == 1].groupby("ibge").n_pres.sum().nlargest(5)
    macros.add("topFivePos", fmt_int(top5.sum()))
    no_top5 = rr_2026(panel(years=COMPLETE_YEARS, ref_years=REFERENCE_YEARS, exclude=set(top5.index)))
    add("B", "Excluding the 5 municipalities with most 2026 positives", no_top5)
    macros.add("RRtopFive", fmt_ratio(no_top5.rr))
    macros.add("RRtopFiveLo", fmt_ratio(no_top5.lo))
    macros.add("RRtopFiveHi", fmt_ratio(no_top5.hi))

    # Supply systems that reported in every reference year and in 2026
    years_by_system = (sab[sab.ano.isin(COMPLETE_YEARS) & sab.mes.isin(WINDOW)]
                       .groupby("cod_forma").ano.agg(lambda a: set(a)))
    fixed = [system for system, years in years_by_system.items() if set(REFERENCE_YEARS) | {2026} <= years]
    fixed_panel = panel(years=COMPLETE_YEARS, ref_years=REFERENCE_YEARS, systems=set(fixed))
    fixed_rr = rr_2026(fixed_panel)
    add("B", "Fixed set of supply systems", fixed_rr, note=f"{len(fixed)} systems")
    macros.add("RRfixed", fmt_ratio(fixed_rr.rr))
    macros.add("RRfixedLo", fmt_ratio(fixed_rr.lo))
    macros.add("RRfixedHi", fmt_ratio(fixed_rr.hi))
    macros.add("fixedSystems", fmt_int(len(fixed)))
    macros.add("systemsTwentySix", fmt_int(sab[sab.ano == 2026].cod_forma.nunique()))
    fixed26 = fixed_panel[fixed_panel.d2026 == 1]
    macros.add("fixedShareAnal", fmt_int(100 * fixed26.n_anal.sum() / anal26))
    macros.add("fixedPosTwentySix", fmt_int(fixed26.n_pres.sum()))

    # --- C. Reference period and window
    add("C", "January--September only",
        rr_2026(panel(years=COMPLETE_YEARS, ref_years=REFERENCE_YEARS, months=tuple(range(1, 10)))))
    years_2017 = tuple(range(2017, 2025)) + (2025, 2026)
    add("C", "Reference: all complete months, 2017--2024",
        rr_2026(panel(years=years_2017, ref_years=tuple(range(2017, 2025)))))
    all_months = rr_2026(panel(years=years_2017, ref_years=tuple(range(2017, 2025)), complete_only=False))
    add("C", "Reference: all reported months, 2017--2024", all_months)
    macros.add("RRallMonths", fmt_ratio(all_months.rr))
    macros.add("RRallMonthsLo", fmt_ratio(all_months.lo))
    macros.add("RRallMonthsHi", fmt_ratio(all_months.hi))
    single = {}
    for year in REFERENCE_YEARS:
        single[year] = rr_2026(panel(years=(year, 2025, 2026), ref_years=(year,)))
        add("C", f"Reference: {year} only", single[year])
    macros.add("RRsingleMin", fmt_ratio(min(e.rr for e in single.values())))
    macros.add("RRsingleMax", fmt_ratio(max(e.rr for e in single.values())))
    macros.add("RRsingleLoMin", fmt_ratio(min(e.lo for e in single.values())))

    table = pd.DataFrame(specs)
    table.to_csv(results_dir / "table3_robustness.csv", index=False, lineterminator="\n")
    macros.add("robN", fmt_int(len(table)))
    macros.add("robMinRR", fmt_ratio(table.rr.min()))
    macros.add("robMaxRR", fmt_ratio(table.rr.max()))
    macros.add("robMinLo", fmt_ratio(table.lo.min()))
    macros.add("robMaxP", fmt_p(table.p.max()))
    claim(table.lo.min() > 1,
          "Under every specification the lower confidence limit of the 2026 rate ratio exceeds 1 "
          "(Secs. III.B and IV).")

    _placebo(panel, macros, results_dir)
    return Robustness(primary, table)


def _negative_binomial(base: pd.DataFrame) -> tuple[Estimate, float]:
    """Negative binomial (NB2) version of the primary model, with the dispersion alpha estimated
    by maximum likelihood; returns the 2026 estimate and alpha."""
    data = drop_never_positive(base, "ibge")
    poisson = smf.glm(f"n_pres ~ {PRIMARY_MODEL}", data=data, family=sm.families.Poisson(),
                      offset=np.log(data.n_anal)).fit()
    start = np.append(poisson.params.to_numpy(), 0.5)  # Poisson estimates and alpha = 0.5 as starting values
    nb = smf.negativebinomial(f"n_pres ~ {PRIMARY_MODEL}", data=data, exposure=data.n_anal).fit(
        start_params=start, method="newton", maxiter=500, disp=0, cov_type="cluster",
        cov_kwds={"groups": pd.factorize(data.ibge)[0]})
    claim(nb.mle_retvals["converged"], "The negative binomial model converges (Table III).")
    ci = nb.conf_int()
    estimate = Estimate(float(np.exp(nb.params["d2026"])), float(np.exp(ci.loc["d2026", 0])),
                        float(np.exp(ci.loc["d2026", 1])), float(nb.pvalues["d2026"]))
    return estimate, float(nb.params["alpha"])


def _bootstrap_crude_ratio(base: pd.DataFrame) -> tuple[float, float, float, int]:
    """Percentile interval of the crude 2026/reference ratio over resamples of municipalities.

    Returns the 2.5% and 97.5% percentiles, the smallest resampled ratio and the number of
    municipalities resampled.
    """
    rng = np.random.default_rng(SEED)
    totals = base.groupby(["ibge", "d2026", "d2025"])[["n_anal", "n_pres"]].sum().reset_index()
    totals = totals[totals.d2025 == 0]
    wide = totals.pivot_table(index="ibge", columns="d2026", values=["n_anal", "n_pres"], fill_value=0)
    pos1, anal1 = wide[("n_pres", 1)].to_numpy(), wide[("n_anal", 1)].to_numpy()
    pos0, anal0 = wide[("n_pres", 0)].to_numpy(), wide[("n_anal", 0)].to_numpy()
    idx = rng.integers(0, len(wide), size=(N_BOOTSTRAP, len(wide)))
    ratios = (pos1[idx].sum(1) / anal1[idx].sum(1)) / (pos0[idx].sum(1) / anal0[idx].sum(1))
    lo, hi = np.percentile(ratios, [2.5, 97.5])
    return lo, hi, ratios.min(), len(wide)


def _year_level_test(table: pd.DataFrame) -> tuple[Estimate, float, int, float, float]:
    """Each year as a single observation: is the log positivity of 2026 (or 2025) outside the
    prediction interval of the reference years' log positivities?

    Returns the 2026 estimate with a t-based interval, its t statistic, the degrees of freedom,
    the standard deviation of the reference years' log positivity and the p value of 2025.
    """
    log_ref = np.log(table[table.year.isin(REFERENCE_YEARS)].pct.to_numpy())
    k = len(log_ref)
    sd = log_ref.std(ddof=1)
    se_pred = sd * np.sqrt(1 + 1 / k)
    pct = table.set_index("year").pct
    t = {y: (np.log(pct.loc[y]) - log_ref.mean()) / se_pred for y in (2025, 2026)}
    p = {y: 2 * stats.t.sf(abs(t[y]), df=k - 1) for y in (2025, 2026)}
    rr = float(np.exp(np.log(pct.loc[2026]) - log_ref.mean()))
    tq = stats.t.ppf(0.975, k - 1)
    estimate = Estimate(rr, rr * np.exp(-tq * se_pred), rr * np.exp(tq * se_pred), p[2026])
    return estimate, t[2026], k - 1, sd, p[2025]


def _municipality_months_with_positive(base: pd.DataFrame) -> Estimate:
    """The primary model with a binary outcome: whether a municipality-month had any positive
    (complementary log-log link, so that the coefficient is again a log rate ratio)."""
    data = drop_never_positive(base, "ibge").assign(any_pos=lambda x: (x.n_pres > 0).astype(int))
    fit = smf.glm(f"any_pos ~ {PRIMARY_MODEL}", data=data,
                  family=sm.families.Binomial(link=sm.families.links.CLogLog()),
                  offset=np.log(data.n_anal)).fit(cov_type="cluster",
                                                  cov_kwds={"groups": pd.factorize(data.ibge)[0]})
    return rate_ratios(fit, ["d2026"])["d2026"]


def _placebo(panel, macros: Macros, results_dir: Path) -> None:
    """Each reference year against the other three, with the primary model."""
    placebo = {}
    for year in REFERENCE_YEARS:
        p = panel(years=REFERENCE_YEARS, ref_years=REFERENCE_YEARS)
        p["d2026"] = (p.ano == year).astype(int)  # the year tested takes the place of 2026
        fit, _ = fit_poisson(p, "d2026 + C(mes) + C(ibge)")
        placebo[year] = rate_ratios(fit, ["d2026"])["d2026"]
    table = pd.DataFrame({year: e._asdict() for year, e in placebo.items()}).T
    table.to_csv(results_dir / "placebo_reference_years.csv", lineterminator="\n")
    macros.add("placeboMin", fmt_ratio(min(e.rr for e in placebo.values())))
    macros.add("placeboMax", fmt_ratio(max(e.rr for e in placebo.values())))
    macros.add("placeboPMin", fmt_p(min(e.p for e in placebo.values())))
    claim(min(e.p for e in placebo.values()) > 0.05,
          "No reference year differs significantly from the other three (placebo test, Sec. III.B).")
