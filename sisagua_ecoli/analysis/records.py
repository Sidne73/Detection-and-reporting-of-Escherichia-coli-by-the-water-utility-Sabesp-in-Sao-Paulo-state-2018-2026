"""What the public record shows about how positives were resolved (Sec. III.E of the paper).

Regulation requires repeat samples after every positive (Portaria GM/MS 888/2021, Art. 27).
SISAGUA has no field for them: the provider describes the action taken in free text (column
PROVIDENCIA_CONTROLE of the file of samples outside the standard). This module counts the
records whose text mentions a repeat sample, those that state its result, and positives
recorded at the same place 1-30 days after an earlier positive.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..config import COMPLETE_YEARS, REFERENCE_YEARS, SAO_JOSE_DOS_CAMPOS, WINDOW
from ..data import ascii_upper
from ..report import Macros, claim, fmt_int

#: Words for a repeat sample (recoleta, recolhida, nova amostra, ...), in upper case without
#: accents; "AMOSRA" is a misspelling that occurs in the records.
REPEAT_SAMPLE = r"RECOLET|RECOLHID|NOVA AMOSTRA|NOVA COLETA|NOVAS AMOSTRAS|AMOSRA RECOLETADA"

#: Words that state the result of a repeat sample (satisfatório, negativo, ausente, conforme).
REPEAT_RESULT = r"SATISF|NEGATIV|AUSEN|CONFORM"

#: The most frequent action text of 2026: "will be evaluated in a critical analysis".
EVALUATED_LATER = "SERA AVALIADO EM ANALISE CRITICA"


def run(records: pd.DataFrame, macros: Macros, results_dir: Path) -> None:
    r = records.copy()
    r["act"] = ascii_upper(r.PROVIDENCIA_CONTROLE)
    r["mentions_repeat"] = r.act.str.contains(REPEAT_SAMPLE)
    r["states_result"] = r.act.str.contains(REPEAT_RESULT)
    in_window = r.ano.isin(COMPLETE_YEARS) & r.mes.isin(WINDOW)

    per_year = r[in_window].groupby("ano").agg(n=("act", "size"), repeat=("mentions_repeat", "sum"))
    per_year.to_csv(results_dir / "records_repeat_mentions.csv", lineterminator="\n")
    share = per_year.repeat / per_year.n
    total_n, total_repeat = per_year.n.sum(), per_year.repeat.sum()
    macros.add("recNAll", fmt_int(total_n))
    macros.add("recRepeatAll", fmt_int(total_repeat))
    macros.add("recRepeatPctAll", fmt_int(100 * total_repeat / total_n))
    macros.add("recNoRepeatAll", fmt_int(total_n - total_repeat))
    macros.add("recNoRepeatPctAll", fmt_int(100 * (1 - total_repeat / total_n)))
    macros.add("recRepeatPctMin", fmt_int(100 * share.min()))
    macros.add("recRepeatPctMax", fmt_int(100 * share.max()))
    macros.add("recRepeatTwentySix", fmt_int(per_year.loc[2026, "repeat"]))
    macros.add("recNoRepeatTwentySix", fmt_int(per_year.loc[2026, "n"] - per_year.loc[2026, "repeat"]))
    macros.add("recNoRepeatPctTwentySix", fmt_int(100 * (1 - share.loc[2026])))
    claim(1 - share.loc[2026] > 0.25,
          "For more than a quarter of the positives of 2026 the recorded action does not mention a repeat "
          "sample (Sec. IV).")

    in_2026 = in_window & (r.ano == 2026)
    macros.add("recResultAll", fmt_int(r[in_window].states_result.sum()))
    macros.add("recResultTwentySix", fmt_int(r[in_2026].states_result.sum()))
    claim(r[in_2026].states_result.sum() == 0,
          "None of the records of 2026 states the result of a repeat sample (Sec. III.E).")
    actions_2026 = r[r.ano == 2026].act.str.rstrip(".").value_counts()
    macros.add("actEvaluatedTwentySix", fmt_int(actions_2026.get(EVALUATED_LATER, 0)))

    # Sao Jose dos Campos, the municipality of Sabesp's public statement on repeat analyses
    sjc = r[in_2026 & (ascii_upper(r.NO_MUNICIPIO).str.strip() == SAO_JOSE_DOS_CAMPOS)]
    macros.add("sjcPosTwentySix", fmt_int(len(sjc)))
    claim(len(sjc) > 0 and sjc.mentions_repeat.all() and not sjc.states_result.any(),
          "Each 2026 record for Sao Jose dos Campos mentions a repeat collection and none states its "
          "result (Sec. III.E).")

    # Positives at the same place 1-30 days after an earlier positive
    located = r[r.place != ""].sort_values(["place", "dt"]).copy()
    located["gap"] = (located.dt - located.groupby("place").dt.shift()).dt.days
    repeats = located[(located.gap >= 1) & (located.gap <= 30)]
    columns = ["ano", "mes", "dt", "gap", "NO_MUNICIPIO", "AREA", "place", "PROVIDENCIA_CONTROLE"]
    repeats[columns].sort_values(["dt", "place"]).to_csv(results_dir / "records_repeat_same_place.csv",
                                                         index=False, lineterminator="\n")
    repeats_2026 = repeats[repeats.ano == 2026]
    macros.add("repTwentySix", fmt_int(len(repeats_2026)))
    macros.add("repGapMin", fmt_int(repeats_2026.gap.min()))
    macros.add("repGapMax", fmt_int(repeats_2026.gap.max()))
    macros.add("repMunis", fmt_int(repeats_2026.ibge.nunique()))
    macros.add("repTwentySixPlaces", fmt_int(repeats_2026.place.nunique()))
    macros.add("repRefYears", fmt_int(len(repeats[repeats.ano.isin(REFERENCE_YEARS)])))
