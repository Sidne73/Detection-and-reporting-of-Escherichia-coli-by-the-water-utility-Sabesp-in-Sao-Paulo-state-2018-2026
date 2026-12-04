"""Figures 1-4 of the paper, in the style of the Physical Review journals.

    fig1_sabesp_series.pdf   Fig. 1   Sabesp's quarterly positivity and municipalities with a positive
    fig2_robustness.pdf      Fig. 2   the rate ratio of 2026 under every specification
    fig3_providers.pdf       Fig. 3   the rate ratio of 2026 for Sabesp and for other providers
    fig4_surveillance.pdf    Fig. 4   health-department surveillance against self-monitoring

Text is typeset with LaTeX (Computer Modern, as in the paper), so a LaTeX installation is
needed. The figures are one column wide (REVTeX ``\\columnwidth``) and drawn with
matplotlib's object-oriented interface, without pyplot or global settings.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, MultipleLocator, NullFormatter

from .config import COMPLETE_YEARS, REFERENCE_YEARS
from .stats import Estimate, clopper_pearson

STYLE = {
    "text.usetex": True,
    "text.latex.preamble": r"\usepackage{amsmath}\usepackage{amssymb}",
    "font.family": "serif", "font.serif": ["Computer Modern Roman"],
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "axes.linewidth": 0.5, "lines.linewidth": 0.8, "lines.markersize": 3.2,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.size": 3.0, "ytick.major.size": 3.0, "xtick.minor.size": 1.6, "ytick.minor.size": 1.6,
    "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
    "xtick.minor.visible": True, "ytick.minor.visible": True,
    "errorbar.capsize": 1.3, "legend.frameon": False, "legend.handlelength": 1.8, "legend.borderaxespad": 0.4,
    "figure.constrained_layout.h_pad": 0.02, "figure.constrained_layout.w_pad": 0.02,
    "savefig.dpi": 600, "pdf.fonttype": 42,
}

COLUMN_WIDTH = 3.4  # inches: REVTeX \columnwidth, 246 pt

SABESP = "#0C5DA5"  # blue: Sabesp
GRAY = "#8C8C8C"    # other providers and the reference years
DARK = "#3B3B3B"    # aggregates, reference lines and annotations

#: Spans of Fig. 1a in which Sabesp's reporting was incomplete (Sec. II.B): the quarters from
#: 2017 that lack three completely reported months, apart from the last, which holds only
#: October 2026 (see results/coverage_sabesp_monthly.csv).
INCOMPLETE_REPORTING = ((2017.0, 2017.25), (2019.0, 2021.5))

#: Headings of the groups of specifications in Fig. 2 (Table III has longer ones).
FIG2_HEADINGS = {"A": "Model", "B": "Outcome and subset", "C": "Reference period and window"}


def write_all(annual, robustness, providers: pd.DataFrame, surveillance, figures_dir: Path) -> None:
    """Draw the four figures into ``figures_dir``.

    The arguments are the results of :mod:`sisagua_ecoli.analysis`: ``annual``
    (:class:`~sisagua_ecoli.analysis.annual.Annual`), ``robustness``
    (:class:`~sisagua_ecoli.analysis.robustness.Robustness`), ``providers`` (the table of
    :func:`sisagua_ecoli.analysis.providers.run`) and ``surveillance``
    (:class:`~sisagua_ecoli.analysis.surveillance.Surveillance`).
    """
    with mpl.rc_context(STYLE):
        figures = {
            "fig1_sabesp_series.pdf": fig1_sabesp_series(annual.quarterly, annual.table),
            "fig2_robustness.pdf": fig2_robustness(robustness.table, robustness.primary["d2026"]),
            "fig3_providers.pdf": fig3_providers(providers),
            "fig4_surveillance.pdf": fig4_surveillance(surveillance.sabesp, surveillance.others, surveillance.pooled),
        }
        for name, fig in figures.items():
            # No creation date in the file, so the same data always give the same bytes
            fig.savefig(figures_dir / name, metadata={"CreationDate": None})


def _panel_label(ax: Axes, text: str, y: float = 0.96) -> None:
    ax.text(0.02, y, text, transform=ax.transAxes, ha="left", va="top")


def _log_axis(axis, ticks) -> None:
    """A logarithmic axis with plain-number labels at ``ticks`` and no minor labels."""
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axis.set_minor_formatter(NullFormatter())


def _no_y_ticks(ax: Axes) -> None:
    ax.tick_params(axis="y", which="both", left=False, right=False)
    ax.yaxis.set_minor_locator(FixedLocator([]))


# --- Fig. 1 -------------------------------------------------------------------------------------

def fig1_sabesp_series(quarterly: pd.DataFrame, annual: pd.DataFrame) -> Figure:
    """(a) Sabesp's positivity per quarter with exact 95% intervals, against the reference value
    of the same quarter; (b) municipalities with at least one positive, January-October."""
    fig = Figure(figsize=(COLUMN_WIDTH, 3.75), layout="constrained")
    ax1, ax2 = fig.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [1.65, 1]})

    # (a) The reference value of each quarter, repeated every year
    reference = quarterly.groupby("q").ref.first()
    x_quarters = np.concatenate([year + (np.arange(1, 5) - 0.5) / 4 for year in range(2017, 2027)])
    ax1.plot(x_quarters, np.tile(reference.to_numpy(), 10), color=GRAY, ls="--", lw=0.7, zorder=1,
             label="Reference years, same quarter")
    for start, end in INCOMPLETE_REPORTING:
        ax1.axvspan(start, end, color="#EDEDED", lw=0, zorder=0)
        ax2.axvspan(start, end, color="#EDEDED", lw=0, zorder=0)

    # Completely reported quarters; a line joins consecutive ones
    full = quarterly[quarterly.complete & (quarterly.nmonths == 3)]
    run_id = (full.x.diff().round(3) != 0.25).cumsum()
    for i, (_, run) in enumerate(full.groupby(run_id)):
        ax1.errorbar(run.x, run.pct, yerr=[run.pct - run.lo, run.hi - run.pct], fmt="o-", color=SABESP, ms=2.8,
                     elinewidth=0.6, mew=0.5, zorder=3, label="Sabesp self-monitoring" if i == 0 else None)

    # The last quarter holds only October 2026: an open marker at mid-October
    october = quarterly[(quarterly.ano == 2026) & (quarterly.q == 4)].iloc[0]
    x_october = 2026 + 9.5 / 12
    ax1.errorbar([x_october], [october.pct], yerr=[[october.pct - october.lo], [october.hi - october.pct]],
                 fmt="o", mfc="white", mec=SABESP, color=SABESP, ms=2.8, elinewidth=0.6, mew=0.6, zorder=3)
    ax1.annotate("Oct.", (x_october, october.pct), xytext=(4, -1), textcoords="offset points", fontsize=6.5,
                 va="center")
    ax1.text(2020.25, 0.178, "incomplete\nreporting", ha="center", va="top", fontsize=6.5, color=DARK)

    handles, labels = ax1.get_legend_handles_labels()
    ax1.legend(handles[::-1], labels[::-1], loc="upper left", bbox_to_anchor=(0.07, 1.0), fontsize=6.5,
               handlelength=2.0, labelspacing=0.3)
    ax1.set_ylabel(r"Positivity (\%)")
    ax1.set_ylim(0, 0.235)
    ax1.yaxis.set_major_locator(MultipleLocator(0.05))
    ax1.yaxis.set_minor_locator(MultipleLocator(0.01))
    _panel_label(ax1, "(a)")

    # (b) Municipalities with a positive in the completely reported years
    years = annual[annual.year.isin(COMPLETE_YEARS)]
    x_years = years.year + 0.42
    is_reference = years.year.isin(REFERENCE_YEARS)
    ax2.plot(x_years[is_reference], years.munis_pos[is_reference], "s", color=GRAY, ms=3.4, mec=GRAY)
    ax2.plot(x_years[~is_reference], years.munis_pos[~is_reference], "o", color=SABESP, ms=3.6)
    for x, n in zip(x_years, years.munis_pos, strict=True):
        ax2.annotate(f"{n}", (x, n), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=6.5)
    ax2.set_ylim(0, 90)
    ax2.yaxis.set_major_locator(MultipleLocator(20))
    ax2.yaxis.set_minor_locator(MultipleLocator(5))
    ax2.set_ylabel("Municipalities\nwith a positive")
    ax2.set_xlim(2017, 2027)
    ax2.xaxis.set_major_locator(MultipleLocator(1))
    ax2.xaxis.set_minor_locator(MultipleLocator(0.25))
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}" if int(v) % 2 == 1 else ""))
    ax2.set_xlabel("Year")
    _panel_label(ax2, "(b)")
    return fig


# --- Fig. 2 -------------------------------------------------------------------------------------

def fig2_robustness(specs: pd.DataFrame, primary: Estimate) -> Figure:
    """Forest plot of the rate ratio of 2026 under each specification of Table III; the shaded
    band is the 95% interval of the primary estimate."""
    fig = Figure(figsize=(COLUMN_WIDTH, 3.7), layout="constrained")
    ax = fig.subplots()
    ticks = []  # (position, label, is a group heading)
    y = 0
    for group, rows in specs.groupby("group", sort=False):
        y += 1
        ticks.append((y, rf"\textit{{{FIG2_HEADINGS[group]}}}", True))
        for _, r in rows.iterrows():
            y += 1
            is_primary = "(primary)" in r.label
            ax.plot([r.lo, r.hi], [y, y], color=SABESP, lw=1.1 if is_primary else 0.8, solid_capstyle="butt")
            ax.plot(r.rr, y, "D" if is_primary else "o", color=SABESP, ms=3.6 if is_primary else 2.8,
                    mfc=SABESP if is_primary else "white", mew=0.7)
            ticks.append((y, rf"\textbf{{{r.short}}}" if is_primary else r.short, False))
    ax.set_yticks([t[0] for t in ticks])
    ax.set_yticklabels([t[1] for t in ticks])
    for label, (_, _, is_heading) in zip(ax.get_yticklabels(), ticks, strict=True):
        label.set_fontsize(7.5 if is_heading else 7)
    ax.set_ylim(y + 0.8, 0.3)
    ax.axvline(1, color=DARK, lw=0.5, ls=":")
    ax.set_xscale("log")
    ax.set_xlim(0.8, 7)
    _log_axis(ax.xaxis, (1, 2, 4))
    _no_y_ticks(ax)
    ax.axvspan(primary.lo, primary.hi, color=SABESP, alpha=0.08, lw=0)
    ax.set_xlabel(r"Rate ratio, 2026 vs reference")
    return fig


# --- Fig. 3 -------------------------------------------------------------------------------------

def fig3_providers(providers: pd.DataFrame) -> Figure:
    """Crude rate ratio of 2026 against the reference years, with exact 95% intervals: Sabesp,
    the other largest providers of Brazil (largest ratio first) and groups of providers."""
    order = pd.concat([providers[providers.kind == "sabesp"],
                       providers[providers.kind == "utility"].sort_values("rr", ascending=False),
                       providers[providers.kind == "aggregate"]])
    fig = Figure(figsize=(COLUMN_WIDTH, 2.85), layout="constrained")
    ax = fig.subplots()
    positions = np.arange(len(order))
    for y, (_, r) in zip(positions, order.iterrows(), strict=True):
        color = SABESP if r.kind == "sabesp" else (DARK if r.kind == "aggregate" else GRAY)
        ax.plot([r.lo, r.hi], [y, y], color=color, lw=1.0 if r.kind != "utility" else 0.8)
        ax.plot(r.rr, y, "D" if r.kind == "sabesp" else ("s" if r.kind == "aggregate" else "o"), color=color,
                ms=3.6 if r.kind == "sabesp" else 2.9)
    ax.axhline(len(order) - (order.kind == "aggregate").sum() - 0.5, color=GRAY, lw=0.4)  # above the groups
    ax.set_yticks(positions)
    ax.set_yticklabels(order.name.str.replace("Sabesp (SP)", r"\textbf{Sabesp (SP)}", regex=False))
    ax.set_ylim(len(order) - 0.4, -0.6)
    ax.axvline(1, color=DARK, lw=0.5, ls=":")
    ax.set_xscale("log")
    ax.set_xlim(0.15, 5)
    _log_axis(ax.xaxis, (0.2, 0.5, 1, 2, 4))
    _no_y_ticks(ax)
    ax.set_xlabel(r"Rate ratio, 2026 vs reference")
    return fig


# --- Fig. 4 -------------------------------------------------------------------------------------

def fig4_surveillance(sabesp: pd.DataFrame, others: pd.DataFrame, pooled: dict) -> Figure:
    """(a) Positivity in health-department surveillance (open markers) and in the providers'
    self-monitoring (filled markers), with exact 95% intervals; (b) the Mantel-Haenszel ratio of
    the two per year, with the pooled ratio as a dashed line."""
    fig = Figure(figsize=(COLUMN_WIDTH, 4.1), layout="constrained")
    ax1, ax2 = fig.subplots(2, 1, sharex=True, gridspec_kw={"height_ratios": [1.35, 1]})
    years = np.array(COMPLETE_YEARS)
    x = np.arange(len(years))
    joined = slice(1, None)  # 2018 is not joined to 2022: 2019-2021 are not compared

    # (a)
    for frame, color, marker in ((sabesp, SABESP, "o"), (others, GRAY, "s")):
        f = frame.loc[list(years)]
        ctl_ci = np.array([clopper_pearson(k, n) for k, n in zip(f.ctl_pos, f.ctl_n, strict=True)]) * 100
        x_vig, x_ctl = x - 0.07, x + 0.07
        ax1.plot(x_vig[joined], f.vig_pct.to_numpy()[joined], ls="--", color=color, lw=0.7)
        ax1.plot(x_ctl[joined], f.ctl_pct.to_numpy()[joined], ls="-", color=color, lw=0.7)
        ax1.errorbar(x_vig, f.vig_pct, yerr=[f.vig_pct - f.vig_lo, f.vig_hi - f.vig_pct], fmt=marker, ls="none",
                     color=color, mfc="white", mew=0.7, ms=3.2, elinewidth=0.6)
        ax1.errorbar(x_ctl, f.ctl_pct, yerr=[f.ctl_pct - ctl_ci[:, 0], ctl_ci[:, 1] - f.ctl_pct], fmt=marker,
                     ls="none", color=color, ms=3.2, elinewidth=0.6)
    ax1.set_yscale("log")
    ax1.set_ylim(0.012, 1.3)
    _log_axis(ax1.yaxis, (0.02, 0.05, 0.1, 0.2, 0.5, 1.0))
    ax1.set_ylabel(r"Positivity (\%)")
    legend_keys = [Line2D([], [], color=SABESP, marker="o", ls="none", ms=3.2),
                   Line2D([], [], color=GRAY, marker="s", ls="none", ms=3.2),
                   Line2D([], [], color="k", marker="o", mfc="white", ls="--", lw=0.7, ms=3.2, mew=0.7),
                   Line2D([], [], color="k", marker="o", ls="-", lw=0.7, ms=3.2)]
    fig.legend(legend_keys,
               ["Sabesp", r"Other S\~ao Paulo providers", "Health surveillance (open)", "Self-monitoring (filled)"],
               loc="outside upper center", ncol=2, fontsize=6.5, handlelength=2.2, columnspacing=1.2,
               labelspacing=0.3)
    _panel_label(ax1, "(a)", y=0.97)

    # (b)
    for frame, color, marker, key in ((sabesp, SABESP, "o", "sabesp"), (others, GRAY, "s", "others")):
        f = frame.loc[list(years)]
        ax2.errorbar(x, f.mh, yerr=[f.mh - f.mh_lo, f.mh_hi - f.mh], fmt=marker, color=color, ms=3.2,
                     elinewidth=0.6, mew=0.6, lw=0)
        ax2.axhline(pooled[key]["rr"], color=color, lw=0.6, ls=(0, (4, 2)))
    # Each label sits just above its line where no error bar crosses it: Sabesp's at the right
    # end, the others' midway between 2023 and 2024.
    ax2.text(len(years) - 0.55, pooled["sabesp"]["rr"] * 1.07, rf"pooled {pooled['sabesp']['rr']:.1f}",
             color=SABESP, fontsize=6.5, ha="right", va="bottom")
    ax2.text(2.55, pooled["others"]["rr"] * 1.05, rf"pooled {pooled['others']['rr']:.1f}", color=DARK,
             fontsize=6.5, ha="center", va="bottom")
    ax2.set_yscale("log")
    ax2.set_ylim(1.5, 30)
    _log_axis(ax2.yaxis, (2, 5, 10, 20))
    ax2.set_ylabel("Surveillance /\nself-monitoring")
    ax2.set_xticks(x)
    ax2.set_xticklabels([str(y) for y in years])
    ax2.xaxis.set_minor_locator(FixedLocator([]))
    ax2.set_xlim(-0.5, len(years) - 0.5)
    _panel_label(ax2, "(b)", y=0.97)
    return fig
