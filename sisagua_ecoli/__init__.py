"""E. coli in Sabesp's drinking-water monitoring, from Brazil's SISAGUA open data.

This package reproduces every number, table and figure of the preprint

    "Detection and reporting of Escherichia coli by the water utility Sabesp in Sao Paulo
    state, Brazil, 2018-2026"

from the official files that Brazil's Ministry of Health publishes on dados.gov.br.

Run ``python -m sisagua_ecoli --help`` from the folder that holds this package to see the
commands. The modules, in the order the data flow through them:

    sources    the official files: names, download addresses, checksums
    extract    official zip files  ->  the small E. coli extracts in data/extracts/
    data       extracts  ->  the observations the analysis uses
    analysis   the analysis, one module per section of the paper
    stats      the statistical methods
    report     the numbers quoted in the paper, and checks of its statements
    tables     Tables I-III (LaTeX)
    figures    Figures 1-4 (PDF)
"""

__version__ = "1.0.0"
