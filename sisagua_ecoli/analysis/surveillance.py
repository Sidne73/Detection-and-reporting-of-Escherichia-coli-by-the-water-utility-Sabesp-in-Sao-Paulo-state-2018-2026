"""Health-department surveillance against the providers' self-monitoring (Sec. III.D, Table II
and Fig. 4 of the paper).

Each surveillance sample is attributed to the provider that reported the same supply system in
the same year in the self-monitoring data. Within each municipality-month, the surveillance
positivity is compared with the provider's own positivity by the Mantel-Haenszel rate ratio;
the pooled ratios of Sabesp and of the other Sao Paulo providers, and the ratio between them,
get their intervals from one bootstrap that resamples municipalities.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import COMPLETE_YEARS, N_BOOTSTRAP, PRIMARY_MODEL, REFERENCE_YEARS, SEED, WINDOW
from ..data import StudyData
from ..report import Macros, claim, fmt_int, fmt_p, fmt_pct, fmt_ratio
from ..stats import clopper_pearson, exact_rate_ratio, fit_poisson, mantel_haenszel, mh_components, rate_ratios

ROUTINE = "Rotina"
DISTRIBUTION_SYSTEM = "SISTEMA DE DISTRIBUIÇÃO"
INSIDE_BUILDINGS = "INTRA-DOMICILIAR / INTRA-PREDIAL"
CONSUMER_CONNECTION = "Cavalete/Hidrômetro"

#: The lower of the two surveillance positivities (%) of public supplies found in the interior of
#: Sao Paulo state by earlier studies, which the Discussion compares with: 0.74% (Dovidauskas et
#: al., 2017) and 0.76% (da Silva and dos Santos, 2024).
EARLIER_STUDIES_PCT = 0.74


@dataclass(frozen=True)
class Surveillance:
    """Attributes:
        sabesp, others: one row per year (index) for Sabesp's systems and for the other Sao
            Paulo providers' systems: surveillance samples, positives and positivity, the
            provider's own positivity, and the Mantel-Haenszel ratio (Table II, Fig. 4).
        pooled: pooled ratios of Sabesp, of the others and their ratio, with bootstrap
            intervals (``blo``, ``bhi``).
    """

    sabesp: pd.DataFrame
    others: pd.DataFrame
    pooled: dict


def run(data: StudyData, macros: Macros, results_dir: Path) -> Surveillance:
    vig = data.vigilancia
    vig = vig[vig.ano.isin(COMPLETE_YEARS) & vig.mes.isin(WINDOW) & (vig.pos | vig.neg)].copy()
    # The operator of each supply system in each year, from the providers' own reports
    operator = data.controle[data.controle.uf == "SP"].groupby(["ano", "cod_forma"]).sabesp.max().reset_index()
    vig = vig.merge(operator, how="left", on=["ano", "cod_forma"])
    macros.add("vigTotal", fmt_int(len(vig)))

    routine_saa = (vig.motivo == ROUTINE) & (vig.tipo_forma == "SAA")
    network = vig[routine_saa & (vig.procedencia == DISTRIBUTION_SYSTEM)]
    network_and_buildings = vig[routine_saa & vig.procedencia.isin([DISTRIBUTION_SYSTEM, INSIDE_BUILDINGS])]
    macros.add("vigNet", fmt_int(len(network)))
    macros.add("vigNetMatched", fmt_int(network.sabesp.notna().sum()))
    points = network[network.sabesp.eq(True)].ponto_coleta.value_counts(normalize=True)
    macros.add("vigCavaleteShare", fmt_int(100 * points.get(CONSUMER_CONNECTION, 0)))
    points = network[network.sabesp.eq(False)].ponto_coleta.value_counts(normalize=True)
    macros.add("vigCavaleteShareOth", fmt_int(100 * points.get(CONSUMER_CONNECTION, 0)))

    by_year, strata = _compare_by_year(network, data.dist, "network")
    by_year_all, _ = _compare_by_year(network_and_buildings, data.dist, "network+intradomiciliary")
    both_sets = pd.concat([by_year, by_year_all])
    both_sets.to_csv(results_dir / "table2_surveillance.csv", index=False, lineterminator="\n")
    sabesp = by_year[by_year.op == "sabesp"].set_index("year")
    others = by_year[by_year.op == "others"].set_index("year")

    pooled = _pooled(strata)
    (results_dir / "surveillance_pooled.json").write_text(json.dumps(pooled, indent=2) + "\n",
                                                          encoding="utf-8", newline="\n")
    _report(sabesp, others, by_year_all, pooled, macros)
    _trend(network, sabesp, macros)
    return Surveillance(sabesp, others, pooled)


def _compare_by_year(samples: pd.DataFrame, dist: pd.DataFrame, label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Surveillance against self-monitoring, per operator (Sabesp, others) and year.

    Returns one row per operator and year, and the Mantel-Haenszel terms of every
    municipality-month stratum (for the pooled ratios).
    """
    rows, strata = [], []
    for is_sabesp, operator in ((True, "sabesp"), (False, "others")):
        surveyed = samples[samples.sabesp.eq(is_sabesp)]
        vig = surveyed.groupby(["ibge", "ano", "mes"]).agg(N1=("pos", "size"), a=("pos", "sum"))
        own = dist[(dist.uf == "SP") & (dist.sabesp == is_sabesp)
                   & dist.ano.isin(COMPLETE_YEARS) & dist.mes.isin(WINDOW)]
        ctl = own.groupby(["ibge", "ano", "mes"]).agg(N0=("n_anal", "sum"), b=("n_pres", "sum"))
        joined = vig.join(ctl, how="inner").reset_index()  # municipality-months with both measurements
        strata.append(mh_components(joined).assign(op=operator))
        for year in COMPLETE_YEARS:
            vy, cy, jy = vig.xs(year, level="ano"), ctl.xs(year, level="ano"), joined[joined.ano == year]
            mh = mantel_haenszel(jy)
            lo, hi = clopper_pearson(vy.a.sum(), vy.N1.sum())
            rows.append(dict(set=label, op=operator, year=year, vig_n=int(vy.N1.sum()), vig_pos=int(vy.a.sum()),
                             vig_pct=100 * vy.a.sum() / vy.N1.sum(), vig_lo=100 * lo, vig_hi=100 * hi,
                             ctl_n=int(cy.N0.sum()), ctl_pos=int(cy.b.sum()), ctl_pct=100 * cy.b.sum() / cy.N0.sum(),
                             strata=len(jy), mh=mh.rr, mh_lo=mh.lo, mh_hi=mh.hi))
    return pd.DataFrame(rows), pd.concat(strata, ignore_index=True)


def _pooled(strata: pd.DataFrame) -> dict:
    """Pooled Mantel-Haenszel ratios of Sabesp and of the other providers, and their ratio.

    The intervals come from one bootstrap that resamples municipalities: a municipality served
    by both enters both sums in the same resample, so the interval of the ratio accounts for
    the correlation between the two.
    """
    rng = np.random.default_rng(SEED + 1)
    per_muni = {op: strata[strata.op == op].groupby("ibge")[["R", "S"]].sum() for op in ("sabesp", "others")}
    units = sorted(set(per_muni["sabesp"].index) | set(per_muni["others"].index))
    idx = rng.integers(0, len(units), size=(N_BOOTSTRAP, len(units)))
    pooled, boots = {}, {}
    for op in ("sabesp", "others"):
        k = strata[strata.op == op]
        mh = mantel_haenszel(k[["a", "N1", "b", "N0"]])
        q = per_muni[op].reindex(units, fill_value=0.0)
        boots[op] = q.R.to_numpy()[idx].sum(1) / q.S.to_numpy()[idx].sum(1)
        blo, bhi = np.percentile(boots[op], [2.5, 97.5])
        pooled[op] = dict(rr=mh.rr, lo=mh.lo, hi=mh.hi, blo=blo, bhi=bhi, strata=len(k), munis=len(per_muni[op]))
    ratio = boots["sabesp"] / boots["others"]
    r_lo, r_hi = np.percentile(ratio, [2.5, 97.5])
    pooled["ratio"] = dict(rr=pooled["sabesp"]["rr"] / pooled["others"]["rr"], blo=r_lo, bhi=r_hi,
                           p_boot_le1=float((ratio <= 1).mean()), municipalities_resampled=len(units))
    return pooled


def _report(sabesp: pd.DataFrame, others: pd.DataFrame, by_year_all: pd.DataFrame, pooled: dict,
            macros: Macros) -> None:
    claim(pooled["ratio"]["blo"] < 1 < pooled["ratio"]["bhi"],
          "The pooled surveillance/self-monitoring ratios of Sabesp and of the other providers do not "
          "differ significantly (Sec. III.D).")
    macros.add("mhBootMunis", fmt_int(pooled["ratio"]["municipalities_resampled"]))
    macros.add("mhMunisOth", fmt_int(pooled["others"]["munis"]))
    macros.add("mhStrataOth", fmt_int(pooled["others"]["strata"]))
    macros.add("mhMunisSab", fmt_int(pooled["sabesp"]["munis"]))
    macros.add("mhStrataSab", fmt_int(pooled["sabesp"]["strata"]))
    for name, key in (("Sab", "sabesp"), ("Oth", "others"), ("Ratio", "ratio")):
        macros.add(f"mh{name}", f"{pooled[key]['rr']:.1f}")
        macros.add(f"mh{name}Lo", f"{pooled[key]['blo']:.1f}")
        macros.add(f"mh{name}Hi", f"{pooled[key]['bhi']:.1f}")

    macros.add("mhSabMin", f"{sabesp.mh.min():.1f}")
    macros.add("mhSabMax", f"{sabesp.mh.max():.1f}")
    macros.add("mhSabMinLo", f"{sabesp.mh_lo.min():.1f}")
    claim(sabesp.mh_lo.min() > 1,
          "In every year the surveillance found E. coli in Sabesp's systems more often than Sabesp's own "
          "monitoring (Sec. III.D).")
    claim(pooled["others"]["blo"] > 1,
          "The other providers' self-monitoring also detects less than the surveillance (Sec. III.D).")
    ref = list(REFERENCE_YEARS)
    macros.add("mhSabRefMin", f"{sabesp.loc[ref].mh.min():.1f}")
    macros.add("mhSabRefMax", f"{sabesp.loc[ref].mh.max():.1f}")
    macros.add("mhSabTwentySix", f"{sabesp.loc[2026].mh:.1f}")
    claim(sabesp.mh.idxmin() == 2026,
          "Sabesp's surveillance/self-monitoring ratio of 2026 is the smallest of the period (Sec. III.D).")
    macros.add("mhOthMin", f"{others.mh.min():.1f}")
    macros.add("mhOthMax", f"{others.mh.max():.1f}")
    all_sabesp = by_year_all[by_year_all.op == "sabesp"]
    macros.add("mhSabAllMin", f"{all_sabesp.mh.min():.1f}")
    macros.add("mhSabAllMax", f"{all_sabesp.mh.max():.1f}")

    macros.add("vigPctSabTwentySix", fmt_pct(sabesp.loc[2026].vig_pct))
    macros.add("vigPctOthTwentySix", fmt_pct(others.loc[2026].vig_pct))
    macros.add("vigNSabTwentySix", fmt_int(sabesp.loc[2026].vig_n))
    macros.add("vigPosSabTwentySix", fmt_int(sabesp.loc[2026].vig_pos))
    claim(sabesp.vig_pct.idxmax() == 2026,
          "The surveillance positivity in Sabesp's systems was highest in 2026 (Sec. III.D).")
    s, o = sabesp.loc[ref], others.loc[ref]
    claim(max(100 * s.vig_pos.sum() / s.vig_n.sum(), sabesp.loc[2026].vig_pct) < EARLIER_STUDIES_PCT,
          "The surveillance positivity in Sabesp's systems, in the reference years and in 2026, is below the "
          "0.74% and 0.76% of earlier studies in the interior of the state (Sec. IV).")
    macros.add("vigPctSabRef", fmt_pct(100 * s.vig_pos.sum() / s.vig_n.sum()))
    macros.add("vigPctOthRef", fmt_pct(100 * o.vig_pos.sum() / o.vig_n.sum()))
    macros.add("ctlPctSabRef", fmt_pct(100 * s.ctl_pos.sum() / s.ctl_n.sum()))
    macros.add("ctlPctOthRef", fmt_pct(100 * o.ctl_pos.sum() / o.ctl_n.sum()))
    macros.add("vigRelSabOthRef", f"{(s.vig_pos.sum() / s.vig_n.sum()) / (o.vig_pos.sum() / o.vig_n.sum()):.2f}")
    macros.add("ctlRelSabOthRef", f"{(s.ctl_pos.sum() / s.ctl_n.sum()) / (o.ctl_pos.sum() / o.ctl_n.sum()):.2f}")


def _trend(network: pd.DataFrame, sabesp: pd.DataFrame, macros: Macros) -> None:
    """The 2026 rise as measured by the surveillance, with the primary model."""

    def panel(is_sabesp: bool) -> pd.DataFrame:
        p = (network[network.sabesp.eq(is_sabesp)].groupby(["ibge", "ano", "mes"])
             .agg(n_anal=("pos", "size"), n_pres=("pos", "sum")).reset_index())
        p["d2025"], p["d2026"] = (p.ano == 2025).astype(int), (p.ano == 2026).astype(int)
        return p

    vt = panel(True)
    e = rate_ratios(fit_poisson(vt, PRIMARY_MODEL)[0], ["d2026", "d2025"])
    macros.add("RRvig", fmt_ratio(e["d2026"].rr))
    macros.add("RRvigLo", fmt_ratio(e["d2026"].lo))
    macros.add("RRvigHi", fmt_ratio(e["d2026"].hi))
    macros.add("pVig", fmt_p(e["d2026"].p))
    macros.add("RRvigTwentyFive", fmt_ratio(e["d2025"].rr))
    macros.add("pVigTwentyFive", fmt_p(e["d2025"].p))
    claim(e["d2026"].lo > 1 and e["d2025"].p > 0.05,
          "The surveillance recorded the 2026 rise in Sabesp's systems, and no change in 2025 (Secs. III.D and IV).")
    t = vt[vt.ano.isin(REFERENCE_YEARS + (2026,))].groupby(vt.ano == 2026)[["n_anal", "n_pres"]].sum()
    crude = exact_rate_ratio(t.loc[True, "n_pres"], t.loc[True, "n_anal"],
                             t.loc[False, "n_pres"], t.loc[False, "n_anal"])
    macros.add("RRvigCrude", fmt_ratio(crude.rr))
    macros.add("RRvigCrudeLo", fmt_ratio(crude.lo))
    macros.add("RRvigCrudeHi", fmt_ratio(crude.hi))

    # Absolute changes (percentage points), 2026 minus the pooled reference years
    ref = sabesp.loc[list(REFERENCE_YEARS)]
    vig_ref, ctl_ref = 100 * ref.vig_pos.sum() / ref.vig_n.sum(), 100 * ref.ctl_pos.sum() / ref.ctl_n.sum()
    vig26, ctl26 = sabesp.loc[2026].vig_pct, sabesp.loc[2026].ctl_pct
    macros.add("absRiseVig", f"{vig26 - vig_ref:.2f}")
    macros.add("absRiseCtl", f"{ctl26 - ctl_ref:.2f}")
    claim(vig26 - vig_ref > ctl26 - ctl_ref and ctl26 / ctl_ref > vig26 / vig_ref,
          "The surveillance measured a larger absolute rise than Sabesp's self-monitoring, but in relative "
          "terms Sabesp's own positivity rose more (Sec. III.D).")

    others = rate_ratios(fit_poisson(panel(False), PRIMARY_MODEL)[0], ["d2026"])["d2026"]
    macros.add("RRvigOth", fmt_ratio(others.rr))
    macros.add("RRvigOthLo", fmt_ratio(others.lo))
    macros.add("RRvigOthHi", fmt_ratio(others.hi))
    claim(others.lo < 1 < others.hi,
          "The surveillance positivity did not change significantly in the other providers' systems in 2026 "
          "(Secs. III.D and IV).")
