"""Comparison with other providers (Sec. III.C and Fig. 3 of the paper).

Crude rate ratios, January-October 2026 against the same months of the reference years, with
exact conditional intervals, for Sabesp, the ten other providers with most analyses in Brazil,
the other providers of Sao Paulo state (with and without Sao Jose do Rio Preto, where most of
their 2026 positives are) and all other providers of Brazil. A Poisson model on
municipality-by-provider units estimates the ratio of Sabesp's rate ratio to that of the other
Sao Paulo providers within the same municipalities.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf

from ..config import COMPLETE_YEARS, REFERENCE_YEARS, SAO_JOSE_DO_RIO_PRETO_IBGE, WINDOW
from ..report import Macros, claim, fmt_int, fmt_p, fmt_pct, fmt_ratio
from ..stats import Estimate, drop_never_positive, exact_rate_ratio, rate_ratios

N_TOP_PROVIDERS = 10


def run(dist: pd.DataFrame, macros: Macros, results_dir: Path) -> pd.DataFrame:
    """Returns one row per provider or group of providers (Fig. 3)."""
    o = dist[dist.mes.isin(WINDOW) & dist.ano.isin(REFERENCE_YEARS + (2026,))].copy()
    o["grp"] = np.where(o.sabesp, "SABESP", o.sigla)
    # Rows without an acronym cannot be attributed to one provider
    named = o[o.ano.isin(REFERENCE_YEARS) & ~o.sabesp & (o.grp != "")]
    analyses = named.groupby("grp").n_anal.sum()
    top = analyses.nlargest(N_TOP_PROVIDERS).index.tolist()
    claim(o[o.ano.isin(REFERENCE_YEARS) & o.sabesp].n_anal.sum() > analyses.max(),
          "Sabesp made more analyses than any other provider in Brazil in the reference years (Sec. III.C).")
    macros.add("secondProvider", top[0].title())
    macros.add("secondProviderAnal", fmt_int(analyses.max()))
    macros.add("cmpTopN", fmt_int(len(top)))
    state_of = o[~o.sabesp].groupby("grp").uf.agg(lambda states: states.mode().iat[0])

    rows = []

    def add(name: str, sub: pd.DataFrame, kind: str) -> None:
        t = sub.groupby(sub.ano == 2026)[["n_anal", "n_pres"]].sum()  # rows: False = reference, True = 2026
        e = exact_rate_ratio(t.loc[True, "n_pres"], t.loc[True, "n_anal"],
                             t.loc[False, "n_pres"], t.loc[False, "n_anal"])
        rows.append(dict(name=name, kind=kind,
                         pos_ref=int(t.loc[False, "n_pres"]), anal_ref=int(t.loc[False, "n_anal"]),
                         pos26=int(t.loc[True, "n_pres"]), anal26=int(t.loc[True, "n_anal"]),
                         rr=e.rr, lo=e.lo, hi=e.hi, p=e.p))

    add("Sabesp (SP)", o[o.sabesp], "sabesp")
    for g in top:
        add(f"{g.title() if len(g) > 4 else g} ({state_of[g]})", o[o.grp == g], "utility")
    others_sp = o[(o.uf == "SP") & ~o.sabesp]
    add("Other providers, S\\~ao Paulo state", others_sp, "aggregate")
    top_muni = others_sp[others_sp.ano == 2026].groupby("ibge").n_pres.sum().idxmax()
    claim(top_muni == SAO_JOSE_DO_RIO_PRETO_IBGE,
          "Sao Jose do Rio Preto is the municipality with most of the other Sao Paulo providers' "
          "positives of 2026 (Sec. III.C).")
    add(r"(without S\~ao Jos\'e do Rio Preto)", others_sp[others_sp.ibge != top_muni], "aggregate")
    add("All other providers, Brazil", o[~o.sabesp], "aggregate")
    cmp = pd.DataFrame(rows)
    cmp.to_csv(results_dir / "fig3_providers.csv", index=False, lineterminator="\n")

    utilities = cmp[cmp.kind == "utility"]
    largest = utilities.loc[utilities.rr.idxmax()]
    macros.add("cmpNextRR", fmt_ratio(largest.rr))
    macros.add("cmpNextName", largest["name"].split(" (")[0])
    macros.add("cmpNUp", fmt_int((utilities.lo > 1).sum()))
    macros.add("cmpNDown", fmt_int((utilities.hi < 1).sum()))

    sp = cmp[cmp.name.str.startswith("Other providers")].iloc[0]
    sp_without = cmp[cmp.name.str.contains("without")].iloc[0]
    brazil = cmp[cmp.name.str.startswith("All other")].iloc[0]
    macros.add("RRspOthers", fmt_ratio(sp.rr))
    macros.add("RRspOthersLo", fmt_ratio(sp.lo))
    macros.add("RRspOthersHi", fmt_ratio(sp.hi))
    macros.add("RRbrOthers", fmt_ratio(brazil.rr))
    macros.add("RRbrOthersLo", fmt_ratio(brazil.lo))
    macros.add("RRbrOthersHi", fmt_ratio(brazil.hi))
    macros.add("pctSpOthersTwentySix", fmt_pct(100 * sp.pos26 / sp.anal26))
    macros.add("pctBrOthersTwentySix", fmt_pct(100 * brazil.pos26 / brazil.anal26))
    sabesp = cmp[cmp.kind == "sabesp"].iloc[0]
    claim(largest.rr < sabesp.lo,
          "No other large Brazilian provider rose comparably: the largest rate ratio among them lies below "
          "Sabesp's lower confidence limit (Sec. IV).")
    claim(brazil.hi < 1, "All other Brazilian providers together decreased (Sec. III.C).")
    sabesp_pct = sabesp.pos26 / sabesp.anal26
    claim(sabesp_pct < sp.pos26 / sp.anal26 and sabesp_pct < brazil.pos26 / brazil.anal26,
          "In 2026 Sabesp's self-reported positivity remained below that of the other Sao Paulo providers "
          "and of the other Brazilian providers (Sec. III.C).")

    in_top = others_sp.ibge == top_muni
    top_pos26 = others_sp[(others_sp.ano == 2026) & in_top].n_pres.sum()
    macros.add("spOthPosTwentySix", fmt_int(sp.pos26))
    macros.add("topOthPosTwentySix", fmt_int(top_pos26))
    macros.add("topOthPosRef", fmt_int(others_sp[others_sp.ano.isin(REFERENCE_YEARS) & in_top].n_pres.sum()))
    macros.add("RRspOthersNoTop", fmt_ratio(sp_without.rr))
    macros.add("RRspOthersNoTopLo", fmt_ratio(sp_without.lo))
    macros.add("RRspOthersNoTopHi", fmt_ratio(sp_without.hi))
    claim(sp.lo > 1 and sp_without.lo < 1,
          "The other Sao Paulo providers rose significantly, but not without Sao Jose do Rio Preto (Sec. III.C).")
    claim(top_pos26 > sp.pos26 / 2,
          "Sao Jose do Rio Preto had most of the other Sao Paulo providers' positives of 2026 (Sec. III.C).")

    # Breadth: municipalities with at least one positive among the other Sao Paulo providers
    with_positive = others_sp.groupby(["ano", "ibge"]).n_pres.sum().gt(0).groupby("ano").sum()
    ref_range = with_positive.loc[list(REFERENCE_YEARS)]
    macros.add("munisPosOthTwentySix", fmt_int(with_positive.loc[2026]))
    macros.add("munisPosOthRefMin", fmt_int(ref_range.min()))
    macros.add("munisPosOthRefMax", fmt_int(ref_range.max()))
    claim(ref_range.min() <= with_positive.loc[2026] <= ref_range.max(),
          "The other Sao Paulo providers' positives of 2026 reached a number of municipalities within "
          "the range of the reference years (Sec. III.C).")

    # Sabesp against the other Sao Paulo providers, within municipalities
    both = within_municipality_ratio(dist)
    without = within_municipality_ratio(dist[dist.ibge != top_muni])["s2026"]
    macros.add("RRdid", fmt_ratio(both["s2026"].rr))
    macros.add("RRdidLo", fmt_ratio(both["s2026"].lo))
    macros.add("RRdidHi", fmt_ratio(both["s2026"].hi))
    macros.add("pDid", fmt_p(both["s2026"].p))
    macros.add("RRdidNoTop", fmt_ratio(without.rr))
    macros.add("RRdidNoTopLo", fmt_ratio(without.lo))
    macros.add("RRdidNoTopHi", fmt_ratio(without.hi))
    macros.add("pDidNoTop", fmt_p(without.p))
    macros.add("RRspOthersModel", fmt_ratio(both["d2026"].rr))
    macros.add("RRspOthersModelLo", fmt_ratio(both["d2026"].lo))
    macros.add("RRspOthersModelHi", fmt_ratio(both["d2026"].hi))
    return cmp


def within_municipality_ratio(dist: pd.DataFrame) -> dict[str, Estimate]:
    """Ratio of Sabesp's 2026 rate ratio to that of the other providers in Sao Paulo state.

    Poisson model on municipality-by-provider units (Sabesp, or the other providers together),
    with calendar-month and unit fixed effects and standard errors clustered by municipality.
    Returns the estimates of ``s2026`` (Sabesp's 2026 rate ratio divided by the others') and
    ``d2026`` (the others' 2026 rate ratio).
    """
    sp = dist[(dist.uf == "SP") & dist.mes.isin(WINDOW) & dist.ano.isin(COMPLETE_YEARS)].copy()
    sp["sab"] = sp.sabesp.astype(int)
    p = sp.groupby(["ibge", "sab", "ano", "mes"])[["n_anal", "n_pres"]].sum().reset_index()
    p["unit"] = p.ibge + "_" + p.sab.astype(str)
    p["d2025"], p["d2026"] = (p.ano == 2025).astype(int), (p.ano == 2026).astype(int)
    p["s2025"], p["s2026"] = p.d2025 * p.sab, p.d2026 * p.sab
    p = drop_never_positive(p, "unit")
    fit = smf.glm("n_pres ~ d2025 + d2026 + s2025 + s2026 + C(mes) + C(unit)", data=p, family=sm.families.Poisson(),
                  offset=np.log(p.n_anal)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(p.ibge)[0]})
    return rate_ratios(fit, ["s2026", "d2026"])
