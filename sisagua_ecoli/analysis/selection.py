"""Which self-monitoring rows are analysed (Sec. II.A of the paper).

Every comparison is between piped supply systems (SAA): the collective alternative supplies
(SAC) that other providers report have a higher positivity, and Sabesp reports none in the
years compared. Rows that are probably swapped entries of presences and absences are dropped
for every provider (see :func:`sisagua_ecoli.data.probable_swap`). This module reports the
numbers the Methods quote about both choices.
"""

from __future__ import annotations

from ..config import COMPLETE_YEARS, REFERENCE_YEARS, WINDOW
from ..data import StudyData
from ..report import Macros, claim, fmt_int


def run(data: StudyData, macros: Macros) -> None:
    network = data.network
    sabesp_types = set(network.loc[network.sabesp & network.ano.isin(COMPLETE_YEARS), "tipo_forma"])
    claim(sabesp_types == {"SAA"},
          "In the years compared, Sabesp reports only piped supply systems (Sec. II.A).")

    # Collective alternative supplies among the other providers of Sao Paulo state
    others_sp = network[(network.uf == "SP") & ~network.sabesp & ~network.swap
                        & network.ano.isin(REFERENCE_YEARS) & network.mes.isin(WINDOW)]
    by_type = others_sp.groupby("tipo_forma")[["n_anal", "n_pres"]].sum()
    sac, saa = by_type.loc["SAC"], by_type.loc["SAA"]
    macros.add("sacShareSpOthersRef", fmt_int(100 * sac.n_anal / by_type.n_anal.sum()))
    macros.add("sacRelSpOthersRef", f"{(sac.n_pres / sac.n_anal) / (saa.n_pres / saa.n_anal):.1f}")

    # Probable swapped entries among the piped systems
    piped = network[network.tipo_forma == "SAA"]
    in_years = piped.ano.isin(COMPLETE_YEARS)
    claim(not (piped.swap & piped.sabesp & in_years).any(),
          "None of Sabesp's rows in the years compared is a probable swapped entry (Sec. II.A).")
    macros.add("swapRowsOthers", fmt_int((piped.swap & ~piped.sabesp & in_years & piped.mes.isin(WINDOW)).sum()))
