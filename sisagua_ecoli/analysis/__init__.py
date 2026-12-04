"""The analysis of the paper, one module per part of it, in the order :func:`run` calls them.

    selection     Sec. II.A    which self-monitoring rows are analysed
    coverage      Sec. II.B    reporting coverage and the reference period
    annual        Sec. III.A   annual and quarterly positivity (Table I, Fig. 1)
    robustness    Sec. III.B   the primary estimate and the other specifications (Table III, Fig. 2)
    providers     Sec. III.C   other providers in Sao Paulo state and in Brazil (Fig. 3)
    surveillance  Sec. III.D   health-department surveillance (Table II, Fig. 4)
    records       Sec. III.E   what the sample-level records show about repeat samples

Each module computes its numbers, adds them to the paper's macros, checks the statements of
its section (:func:`sisagua_ecoli.report.claim`) and writes its intermediate results as CSV.
"""

from __future__ import annotations

import logging
from pathlib import Path

from .. import figures, tables
from ..config import REFERENCE_YEARS_TEXT, WINDOW_TEXT
from ..data import load
from ..report import Macros
from . import annual, coverage, providers, records, robustness, selection, surveillance

log = logging.getLogger("sisagua_ecoli")


def run(extract_dir: Path, output_dir: Path, with_figures: bool = True) -> Macros:
    """Compute every number, table and figure of the paper from the extracts.

    Writes, under ``output_dir``:

        numbers.tex   the LaTeX macros that carry every number into the text of the paper
        tables/       Tables I-III (LaTeX)
        figures/      Figures 1-4 (PDF), unless ``with_figures`` is false
        results/      intermediate results (CSV and JSON), for inspection

    Returns the macros.
    """
    tables_dir, figures_dir, results_dir = (output_dir / name for name in ("tables", "figures", "results"))
    for folder in (tables_dir, figures_dir, results_dir):
        folder.mkdir(parents=True, exist_ok=True)

    log.info("Reading the extracts in %s", extract_dir)
    data = load(extract_dir)
    macros = Macros()
    macros.add("refYearsText", REFERENCE_YEARS_TEXT)
    macros.add("windowText", WINDOW_TEXT)

    log.info("Sec. II     selection of rows and reporting coverage")
    selection.run(data, macros)
    cov = coverage.run(data.sabesp, macros, results_dir)
    log.info("Sec. III.A  annual and quarterly positivity")
    ann = annual.run(data.sabesp, cov, data.records, macros, results_dir)
    log.info("Sec. III.B  primary estimate and robustness")
    rob = robustness.run(data.sabesp, cov, ann, macros, results_dir)
    log.info("Sec. III.C  other providers")
    cmp = providers.run(data.dist, macros, results_dir)
    log.info("Sec. III.D  health-department surveillance")
    surv = surveillance.run(data, macros, results_dir)
    log.info("Sec. III.E  sample-level records")
    records.run(data.records, macros, results_dir)

    tables.table1_annual(ann.table, tables_dir / "table1_annual.tex")
    tables.table2_surveillance(surv.sabesp, surv.others, surv.pooled, tables_dir / "table2_surveillance.tex")
    tables.table3_robustness(rob.table, tables_dir / "table3_robustness.tex")
    if with_figures:
        log.info("Figures (LaTeX typesetting)")
        figures.write_all(ann, rob, cmp, surv, figures_dir)

    macros.write_tex(output_dir / "numbers.tex")
    macros.write_json(results_dir / "numbers.json")
    log.info("Done: %d numbers in %s, 3 tables%s, every statement checked against the data.",
             len(macros), output_dir / "numbers.tex", ", 4 figures" if with_figures else "")
    return macros
