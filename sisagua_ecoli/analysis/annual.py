"""Sabesp's annual and quarterly positivity (Sec. III.A, Table I and Fig. 1 of the paper)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import COMPLETE_YEARS, REFERENCE_YEARS, WINDOW, YEARS
from ..report import Macros, claim, fmt_int, fmt_pct
from ..stats import clopper_pearson
from .coverage import Coverage

QUARTERS = ("first", "second", "third", "fourth")


@dataclass(frozen=True)
class Annual:
    """Attributes:
        table: one row per year, January-October (Table I): analyses, positives, positivity
            with its exact 95% interval, municipalities with a positive, and the share of
            positives with a sample-level record.
        quarterly: positivity per quarter from 2017, with the reference value of the same
            quarter (Fig. 1a).
    """

    table: pd.DataFrame
    quarterly: pd.DataFrame


def run(sab: pd.DataFrame, coverage: Coverage, records: pd.DataFrame, macros: Macros,
        results_dir: Path) -> Annual:
    table = annual_table(sab, coverage.monthly, records)
    table.to_csv(results_dir / "table1_sabesp_annual.csv", index=False, lineterminator="\n")
    _report_years(table, sab, macros)
    _report_months(coverage.monthly, macros)
    quarterly = quarterly_table(coverage.monthly)
    quarterly.to_csv(results_dir / "fig1_quarterly.csv", index=False, lineterminator="\n")
    _report_quarters(quarterly, macros)
    return Annual(table, quarterly)


def annual_table(sab: pd.DataFrame, monthly: pd.DataFrame, records: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year in YEARS:
        s = sab[(sab.ano == year) & sab.mes.isin(WINDOW)]
        c = monthly[(monthly.ano == year) & monthly.mes.isin(WINDOW)]
        k, n = s.n_pres.sum(), s.n_anal.sum()
        lo, hi = clopper_pearson(k, n)
        # Corroboration: positives that have a sample-level record in the same municipality and month
        counted = s.groupby(["mes", "ibge"]).n_pres.sum()
        recorded = records[(records.ano == year) & records.mes.isin(WINDOW)].groupby(["mes", "ibge"]).size()
        both = pd.concat([counted.rename("counted"), recorded.rename("recorded")], axis=1).fillna(0)
        matched = np.minimum(both.counted, both.recorded).sum()
        rows.append(dict(year=year, complete=year in COMPLETE_YEARS,
                         munis_min=int(c.munis.min()), munis_max=int(c.munis.max()),
                         analyses=int(n), positives=int(k), pct=100 * k / n, lo=100 * lo, hi=100 * hi,
                         munis_pos=int(s.loc[s.n_pres > 0, "ibge"].nunique()),
                         records=int(recorded.sum()), pct_matched=100 * matched / k if k else np.nan))
    return pd.DataFrame(rows)


def _report_years(table: pd.DataFrame, sab: pd.DataFrame, macros: Macros) -> None:
    ref = table[table.year.isin(REFERENCE_YEARS)]
    by_year = table.set_index("year")
    y26, y25 = by_year.loc[2026], by_year.loc[2025]
    ref_pos, ref_anal = int(ref.positives.sum()), int(ref.analyses.sum())
    macros.add("posTwentySix", fmt_int(y26.positives))
    macros.add("analTwentySix", fmt_int(y26.analyses))
    macros.add("pctTwentySix", fmt_pct(y26.pct))
    macros.add("pctTwentySixLo", fmt_pct(y26.lo))
    macros.add("pctTwentySixHi", fmt_pct(y26.hi))
    macros.add("posTwentyFive", fmt_int(y25.positives))
    macros.add("analTwentyFive", fmt_int(y25.analyses))
    macros.add("pctTwentyFive", fmt_pct(y25.pct))
    macros.add("posRef", fmt_int(ref_pos))
    macros.add("analRef", fmt_int(ref_anal))
    macros.add("pctRef", fmt_pct(100 * ref_pos / ref_anal))
    macros.add("pctRefMin", fmt_pct(ref.pct.min()))
    macros.add("pctRefMax", fmt_pct(ref.pct.max()))
    macros.add("analRefMin", fmt_int(ref.analyses.min()))
    macros.add("analRefMax", fmt_int(ref.analyses.max()))
    claim(y26.lo > ref.hi.max(),
          "The 2026 positivity lies above the upper confidence limit of every reference year (Sec. III.A).")
    claim(y26.pct_matched == 100 and y26.records == y26.positives,
          "Each of the positives of 2026 has its own sample-level record (Sec. III.A).")

    macros.add("munisPosTwentySix", fmt_int(y26.munis_pos))
    macros.add("munisPosTwentyFive", fmt_int(y25.munis_pos))
    macros.add("munisPosRefMin", fmt_int(ref.munis_pos.min()))
    macros.add("munisPosRefMax", fmt_int(ref.munis_pos.max()))
    claim(y26.munis_pos > ref.munis_pos.max(),
          "Positives were more widespread in 2026: more municipalities had one than in any reference year "
          "(Sec. III.A).")
    claim(1.5 <= y26.munis_pos / ref.munis_pos.mean() < 2.5,
          "In 2026 positives occurred in about twice as many municipalities as in a reference year: the "
          "ratio to the reference-year mean rounds to 2 (Sec. IV).")
    macros.add("munisReportingTwentySix", fmt_int(sab[sab.ano == 2026].ibge.nunique()))
    macros.add("pctEarlyMax", fmt_pct(table[table.year.between(2014, 2016)].pct.max()))
    macros.add("recordsTwentySix", fmt_int(y26.records))

    from_2018 = table[table.year >= 2018].pct_matched.dropna()
    claim((from_2018 >= 90).all(),
          "From 2018, at least 90% of each year's positives have a sample-level record (Table I).")
    macros.add("matchedFromYear", "2018")
    macros.add("matchedMinFrom", fmt_int(np.floor(from_2018.min())))
    macros.add("matchedCompleteMin", fmt_int(np.floor(table[table.complete].pct_matched.min())))
    early = table[table.year.between(2014, 2017)].pct_matched
    macros.add("matchedEarlyMin", fmt_int(early.min()))
    macros.add("matchedEarlyMax", fmt_int(early.max()))


def _report_months(monthly: pd.DataFrame, macros: Macros) -> None:
    m26 = monthly[monthly.ano == 2026].set_index("mes")
    macros.add("posOctTwentySix", fmt_int(m26.loc[10, "pos"]))
    macros.add("analOctTwentySix", fmt_int(m26.loc[10, "anal"]))
    macros.add("pctOctTwentySix", fmt_pct(100 * m26.loc[10, "pos"] / m26.loc[10, "anal"]))
    oct_ref = monthly[monthly.ano.isin(REFERENCE_YEARS) & (monthly.mes == 10)]
    macros.add("pctOctRef", fmt_pct(100 * oct_ref.pos.sum() / oct_ref.anal.sum()))
    q1 = monthly[(monthly.ano == 2026) & monthly.mes.isin([1, 2, 3])]
    macros.add("posQOneTwentySix", fmt_int(q1.pos.sum()))
    macros.add("posMayTwentySix", fmt_int(m26.loc[5, "pos"]))


def quarterly_table(monthly: pd.DataFrame) -> pd.DataFrame:
    """Positivity per quarter from 2017, with its exact 95% interval and the reference value."""
    m = monthly.assign(q=(monthly.mes - 1) // 3 + 1)
    q = m.groupby(["ano", "q"]).agg(anal=("anal", "sum"), pos=("pos", "sum"), complete=("complete", "all"),
                                    nmonths=("mes", "size")).reset_index()
    q = q[q.ano >= 2017].copy()
    ref = q[q.ano.isin(REFERENCE_YEARS)].groupby("q")[["anal", "pos"]].sum()
    ref = 100 * ref.pos / ref.anal
    q["pct"] = 100 * q.pos / q.anal
    ci = np.array([clopper_pearson(k, n) for k, n in zip(q.pos, q.anal, strict=True)]) * 100
    q["lo"], q["hi"] = ci[:, 0], ci[:, 1]
    q["x"] = q.ano + (q.q - 0.5) / 4  # position on the time axis of Fig. 1
    q["ref"] = q.q.map(ref)
    return q


def _report_quarters(q: pd.DataFrame, macros: Macros) -> None:
    def name(row: pd.Series) -> str:
        return f"the {QUARTERS[int(row.q) - 1]} quarter of {int(row.ano)}"

    full = q[(q.nmonths == 3) & q.complete].sort_values("x")  # complete quarters with three months
    above = (full.lo > full.ref).to_numpy()
    first = len(above)  # first quarter of the final run of quarters whose lower limit exceeds the reference
    while first > 0 and above[first - 1]:
        first -= 1
    claim(first < len(above),
          "The lower confidence limit of the last complete quarter lies above its reference value (Sec. III.A).")
    macros.add("qAboveFrom", name(full.iloc[first]))
    macros.add("qAboveN", fmt_int(len(above) - first))
    macros.add("qAboveTo", name(full.iloc[-1]))
    peak = full.loc[full.pct.idxmax()]
    macros.add("qPeak", fmt_pct(full.pct.max()))
    macros.add("qPeakWhen", name(peak))
    macros.add("qRefPeakQ", fmt_pct(peak.ref))
