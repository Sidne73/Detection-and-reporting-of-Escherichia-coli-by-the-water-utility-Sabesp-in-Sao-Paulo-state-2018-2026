# Detection and reporting of *Escherichia coli* by the water utility Sabesp in São Paulo state, Brazil, 2018–2026: code and data

This release reproduces every number, table and figure of the preprint

> Natzuka Junior, S. (2026). *Detection and reporting of Escherichia coli by the water utility
> Sabesp in São Paulo state, Brazil, 2018–2026.* Preprint, medRxiv.

from the open data of SISAGUA, the drinking-water quality information system of Brazil's
Ministry of Health. Its central result: in January–October 2026, Sabesp reported 142 positive
*E. coli* analyses in 137,591 (0.103%), against 195 in 574,774 (0.0339%) in the same months of
2018 and 2022–2024; with calendar-month and municipality fixed effects, the rate ratio is 3.03
(95% CI 2.05–4.47).

## Reproduce the paper

You need Python 3.12 or later and, for the figures, LaTeX (TeX Live, MiKTeX or MacTeX).
In this folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m sisagua_ecoli analyse
```

In about a minute, the analysis reads the extracts in `data/extracts/` and writes `outputs/`:

| Output | In the paper |
|---|---|
| `outputs/numbers.tex` | Every number in the text, as LaTeX macros |
| `outputs/tables/table1_annual.tex` | Table I |
| `outputs/tables/table2_surveillance.tex` | Table II |
| `outputs/tables/table3_robustness.tex` | Table III (appendix) |
| `outputs/figures/fig1_sabesp_series.pdf` | Fig. 1 |
| `outputs/figures/fig2_robustness.pdf` | Fig. 2 |
| `outputs/figures/fig3_providers.pdf` | Fig. 3 |
| `outputs/figures/fig4_surveillance.pdf` | Fig. 4 |
| `outputs/results/` | Intermediate results (CSV and JSON), for inspection |

Without LaTeX, run `python -m sisagua_ecoli analyse --no-figures`: every number and table is
still computed. The `outputs/` folder of this release was written by
`python -m sisagua_ecoli analyse`.

## How the numbers reach the paper, and how its statements are checked

No number in the paper is typed by hand. Each one is a LaTeX macro that the analysis writes to
`outputs/numbers.tex`, which the paper reads with `\input{numbers.tex}`. For example, that file
defines `\RRTwentySix` as `3.03`, and the paper writes `\RRTwentySix{}`.

Statements in the paper that depend on the data are checked each time the analysis runs. Two
examples: the 2026 positivity lies above the upper confidence limit of every reference year;
none of the records of 2026 states the result of a repeat sample. There are 35 such checks
(search the code for `claim(`). If the data contradict one, the analysis stops with an error
that quotes the statement and its section of the paper; it does not write numbers for a text
that the data no longer support.

## From the official files to the extracts

The extracts in `data/extracts/` (47 MB) hold the *E. coli* rows of the official files
(3.1 GB). To rebuild them:

```bash
python -m sisagua_ecoli download   # the 27 official zip files, into data/raw/
python -m sisagua_ecoli verify     # are they the files used in the paper?
python -m sisagua_ecoli extract    # rebuild data/extracts/ (about ten minutes)
python -m sisagua_ecoli verify     # are the rebuilt extracts those of this release?
```

The Ministry updates the files of the current year every month, so files downloaded after
3 December 2026 can differ from those used in the paper; `verify` says which.
[`data/README.md`](data/README.md) describes the sources, their licence and every column of
the extracts.

## The code

The package `sisagua_ecoli/` follows the paper section by section:

| Paper | Code |
|---|---|
| II.A Data | `sources.py` (the official files), `extract.py` (official files → extracts), `data.py` (extracts → observations), `analysis/selection.py` |
| II.B Reference period and window | `config.py` (every design choice, in one place), `analysis/coverage.py` |
| II.C Statistical analysis | `stats.py` |
| III.A Positivity tripled in 2026 · Table I · Fig. 1 | `analysis/annual.py` |
| III.B Consistency across alternative specifications · Table III · Fig. 2 | `analysis/robustness.py` |
| III.C Comparison with other providers in São Paulo and Brazil · Fig. 3 | `analysis/providers.py` |
| III.D Health surveillance detects *E. coli* eight times as often · Table II · Fig. 4 | `analysis/surveillance.py` |
| III.E Incomplete public records of follow-up actions | `analysis/records.py` |
| Tables and figures | `tables.py`, `figures.py` |
| Formatting of numbers, LaTeX macros, checks of statements | `report.py` |
| Command line | `__main__.py` (`python -m sisagua_ecoli --help`) |

Each module starts with a description of what it does and which part of the paper it serves.

## Tests

```bash
pip install pytest==9.2.0
python -m pytest
```

The 74 tests take about half a minute. They check:

- the statistical methods, against independent computations and against simulated data with
  a known rate ratio;
- the formatting of numbers;
- the checksums of the extracts and the pseudonymous place keys;
- a full run of the analysis against `outputs/`. The numbers and tables must match character
  for character, and the intermediate results to a relative tolerance of 10⁻⁶.

## Reproducibility

- The two bootstraps use a fixed seed (`SEED` in `config.py`), so every run gives the same
  intervals.
- Every text output (numbers, tables, results) is identical, byte for byte, from one run to the
  next. The figures are identical in content but not in bytes, because matplotlib gives the
  fonts embedded in a PDF random names.
- The outputs were produced with Python 3.14.6, the package versions in `requirements.txt` and
  MiKTeX, on Windows 11. A run with Python 3.12.10 and the same package versions reproduces
  them: the text outputs byte for byte, the figures pixel for pixel at 300 dpi.
- The outputs were compared with those of the paper: all 241 numbers, the three tables and
  the intermediate results are identical, and the four figures render identically, pixel for
  pixel at 300 dpi.
- The extracts were rebuilt from the official files and compared with those used in the
  paper: they are identical.

## Licence and privacy

The code is released under the MIT licence ([`LICENSE`](LICENSE)). The SISAGUA data are
published by Brazil's Ministry of Health under a Creative Commons Attribution (CC BY) licence.
The extracts in `data/extracts/` and the results in `outputs/` are derived from them and are
redistributed under the same licence; attribute the source as *Ministério da Saúde, SISAGUA,
dados.gov.br*.

The official records of samples outside the standard give the street address and the
coordinates of each sampling point. The extract replaces them with a pseudonymous key. The key
shows when positives recur at the same place without republishing the address. See
[`data/README.md`](data/README.md).

## Citation

Every version of this code and data is archived on Zenodo, which gives it a DOI. Please cite
the version you used, and the paper it accompanies (above). [`CITATION.cff`](CITATION.cff)
gives both in machine-readable form; GitHub shows it as "Cite this repository".

## Author and funding

Sidney Natzuka Junior ([ORCID 0009-0003-4756-6108](https://orcid.org/0009-0003-4756-6108)) ·
Instituto de Física Teórica, Universidade Estadual Paulista (UNESP), São Paulo, Brazil ·
sidney.natzuka@unesp.br

The author acknowledges financial support from the Coordenação de Aperfeiçoamento de Pessoal de
Nível Superior – Brasil (CAPES), Finance Code 001, Grant No. 88887.142182/2025-00.
