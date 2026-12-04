"""Tables I-III of the paper, as LaTeX (REVTeX ``ruledtabular``) to be read with ``\\input``.

    table1_annual.tex        Table I    Sabesp's self-monitoring, January-October of each year
    table2_surveillance.tex  Table II   health-department surveillance against self-monitoring
    table3_robustness.tex    Table III  the rate ratio of 2026 under every specification
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import COMPLETE_YEARS
from .report import fmt_ci, fmt_int, fmt_p, fmt_pct, fmt_ratio

GROUP_HEADINGS = {"A": "Statistical model", "B": "Outcome and subset", "C": "Reference period and window"}


def _write(lines: list[str], path: Path) -> None:
    body = [r"\begin{ruledtabular}"] + lines + [r"\end{tabular}", r"\end{ruledtabular}"]
    path.write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")


def table1_annual(annual: pd.DataFrame, path: Path) -> None:
    lines = [r"\begin{tabular}{lcrrcrc}",
             r"Year & Municipalities & Analyses & Positives & Positivity, \% (95\% CI) & Municipalities & "
             r"Positives with a \\",
             r" & reporting\footnotemark[1] & & & & with $\geq$1 positive & sample-level record (\%) \\",
             r"\hline"]
    for _, r in annual.iterrows():
        year = f"{r.year}" + ("" if r.complete else r"\footnotemark[2]")
        year = rf"\textbf{{{year}}}" if r.year == 2026 else year
        munis = f"{r.munis_min}--{r.munis_max}" if r.munis_min != r.munis_max else f"{r.munis_min}"
        lines.append(f"{year} & {munis} & {fmt_int(r.analyses)} & {r.positives} & "
                     f"{fmt_pct(r.pct)} ({fmt_pct(r.lo)}--{fmt_pct(r.hi)}) & {r.munis_pos} & {r.pct_matched:.0f} \\\\")
    _write(lines, path)


def table2_surveillance(sabesp: pd.DataFrame, others: pd.DataFrame, pooled: dict, path: Path) -> None:
    lines = [r"\begin{tabular}{lrrcccc}",
             r" & \multicolumn{3}{c}{Surveillance, Sabesp systems} & Self-monitoring, Sabesp & "
             r"\multicolumn{2}{c}{Surveillance/self-monitoring ratio\footnotemark[1]} \\",
             r"\cline{2-4}\cline{6-7}",
             r"Year & Samples & Positives & \% (95\% CI) & \% & Sabesp & Other S\~ao Paulo providers \\",
             r"\hline"]
    for year in COMPLETE_YEARS:
        s, o = sabesp.loc[year], others.loc[year]
        label = rf"\textbf{{{year}}}" if year == 2026 else f"{year}"
        lines.append(f"{label} & {fmt_int(s.vig_n)} & {s.vig_pos} & {fmt_pct(s.vig_pct)} "
                     f"({fmt_pct(s.vig_lo)}--{fmt_pct(s.vig_hi)}) & {fmt_pct(s.ctl_pct)} & "
                     f"{s.mh:.1f} ({s.mh_lo:.1f}--{s.mh_hi:.1f}) & {o.mh:.1f} ({o.mh_lo:.1f}--{o.mh_hi:.1f}) \\\\")
    sab, oth = pooled["sabesp"], pooled["others"]
    lines += [r"\hline",
              rf"Pooled & & & & & {sab['rr']:.1f} ({sab['blo']:.1f}--{sab['bhi']:.1f}) & "
              rf"{oth['rr']:.1f} ({oth['blo']:.1f}--{oth['bhi']:.1f}) \\"]
    _write(lines, path)


def table3_robustness(specs: pd.DataFrame, path: Path) -> None:
    lines = [r"\begin{tabular}{lccc}", r"Specification & RR & 95\% CI & $p$ \\", r"\hline"]
    for group, rows in specs.groupby("group", sort=False):
        lines.append(rf"\multicolumn{{4}}{{l}}{{\textit{{{GROUP_HEADINGS[group]}}}}} \\")
        for _, r in rows.iterrows():
            label = r.label.replace(" (primary)", "")
            label = rf"\textbf{{{label}}}" if "(primary)" in r.label else label
            p = "--" if np.isnan(r.p) else fmt_p(r.p)
            lines.append(rf"\quad {label} & {fmt_ratio(r.rr)} & {fmt_ci(r.lo, r.hi)} & {p} \\")
    _write(lines, path)
