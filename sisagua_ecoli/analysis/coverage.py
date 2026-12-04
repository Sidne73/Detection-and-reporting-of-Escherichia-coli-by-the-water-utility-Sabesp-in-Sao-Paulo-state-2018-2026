"""Reporting coverage and the reference period (Sec. II.B of the paper).

Sabesp's reports to SISAGUA were incomplete in several years: in some months many of its
municipalities reported nothing. A month is complete if at least 95% of the largest monthly
number of municipalities reported in it. The reference years are the years before 2025 in
which every month was complete: 2018 and 2022-2024.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import COMPLETE_YEARS, COVERAGE_FRACTION
from ..report import Macros, claim, fmt_int


@dataclass(frozen=True)
class Coverage:
    """Sabesp's monthly reporting.

    Attributes:
        monthly: one row per year and month, with the number of municipalities reporting
            (``munis``), analyses (``anal``), positives (``pos``), whether the month is
            complete, and the share of municipalities with a positive (``share_mm_pos``).
        complete_months: the (year, month) pairs of the complete months.
        max_munis: the largest monthly number of municipalities reporting.
    """

    monthly: pd.DataFrame
    complete_months: frozenset
    max_munis: int


def run(sab: pd.DataFrame, macros: Macros, results_dir: Path) -> Coverage:
    cov = sab.groupby(["ano", "mes"]).agg(munis=("ibge", "nunique"), anal=("n_anal", "sum"),
                                          pos=("n_pres", "sum")).reset_index()
    max_munis = int(cov.munis.max())
    cov["complete"] = cov.munis >= COVERAGE_FRACTION * max_munis
    has_positive = sab.groupby(["ano", "mes", "ibge"]).n_pres.sum().gt(0).groupby(["ano", "mes"]).mean()
    cov = cov.merge(has_positive.rename("share_mm_pos").reset_index(), on=["ano", "mes"])
    cov.to_csv(results_dir / "coverage_sabesp_monthly.csv", index=False, lineterminator="\n")

    complete_years = sorted(year for year, months in cov.groupby("ano") if months.complete.all())
    claim(tuple(complete_years) == COMPLETE_YEARS,
          "Sabesp reported completely in every month of 2018 and 2022-2026, and only then (Sec. II.B).")
    complete_months = frozenset(map(tuple, cov.loc[cov.complete, ["ano", "mes"]].values))

    # The thresholds, in whole percent of max_munis, that select the same complete years as 95%
    month_min = cov.groupby("ano").munis.min()
    best_incomplete = month_min[~month_min.index.isin(COMPLETE_YEARS)].max()
    worst_complete = month_min[month_min.index.isin(COMPLETE_YEARS)].min()
    lowest = np.floor(100 * best_incomplete / max_munis) + 1
    highest = np.floor(100 * worst_complete / max_munis)
    macros.add("thrLo", fmt_int(lowest))
    macros.add("thrHi", fmt_int(highest))
    claim(lowest <= 100 * COVERAGE_FRACTION <= highest,
          "Every threshold from thrLo% to thrHi%, 95% included, selects the same complete years (Sec. II.B).")

    before = cov[cov.ano.between(2017, 2024)]
    incomplete, complete = before[~before.complete], before[before.complete]
    macros.add("maxMunis", fmt_int(max_munis))
    macros.add("coverageThreshold", fmt_int(np.ceil(COVERAGE_FRACTION * max_munis)))
    macros.add("munisMinComplete", fmt_int(cov[cov.complete & cov.ano.isin(COMPLETE_YEARS)].munis.min()))
    macros.add("incMonths", fmt_int(len(incomplete)))
    macros.add("incMunisMin", fmt_int(incomplete.munis.min()))
    macros.add("incMunisMax", fmt_int(incomplete.munis.max()))
    macros.add("incAnalShare", fmt_int(100 * incomplete.anal.mean() / complete.anal.mean()))
    macros.add("incPosShare", fmt_int(100 * incomplete.pos.mean() / complete.pos.mean()))
    macros.add("incShareMMPos", f"{100 * incomplete.share_mm_pos.mean():.1f}")
    macros.add("comShareMMPos", f"{100 * complete.share_mm_pos.mean():.1f}")

    early = cov[cov.ano.between(2014, 2016)]
    macros.add("munisEarlyMax", fmt_int(early.munis.max()))
    macros.add("earlyMunisMean", fmt_int(early.munis.mean()))
    macros.add("earlyShareMMPos", f"{100 * early.share_mm_pos.mean():.1f}")
    return Coverage(cov, complete_months, max_munis)
