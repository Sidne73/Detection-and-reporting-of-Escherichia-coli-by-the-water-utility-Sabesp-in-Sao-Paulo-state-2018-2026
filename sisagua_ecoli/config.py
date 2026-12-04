"""Design of the study and default locations of inputs and outputs.

Every choice below was fixed before any rate ratio was estimated, and each is described in
the Methods section of the paper (Sec. II).
"""

from pathlib import Path

# --- Years and months -----------------------------------------------------------------------

#: Years of data used (the official files exist from 2014).
YEARS = tuple(range(2014, 2027))

#: Reference years: the years before 2025 in which Sabesp reported in every month (Sec. II.B).
REFERENCE_YEARS = (2018, 2022, 2023, 2024)
REFERENCE_YEARS_TEXT = "2018 and 2022--2024"  # as written in the paper (LaTeX)

#: Years with complete reporting: the reference years and the two years compared with them.
COMPLETE_YEARS = REFERENCE_YEARS + (2025, 2026)

#: Months compared: January to October, the months published for 2026 when the data were
#: downloaded (3 December 2026).
WINDOW = tuple(range(1, 11))
WINDOW_TEXT = "January--October"  # as written in the paper (LaTeX)

#: A month is completely reported if at least this fraction of the largest monthly number of
#: municipalities reported in it (Sec. II.B).
COVERAGE_FRACTION = 0.95

# --- Places ---------------------------------------------------------------------------------

#: IBGE code of the city of Sao Paulo (a robustness check leaves it out, Sec. III.B).
CAPITAL_IBGE = "355030"

#: IBGE code of Sao Jose do Rio Preto, named in Sec. III.C.
SAO_JOSE_DO_RIO_PRETO_IBGE = "354980"

#: Name of the municipality of Sabesp's public statement quoted in Sec. III.E (without accents).
SAO_JOSE_DOS_CAMPOS = "SAO JOSE DOS CAMPOS"

# --- Models ---------------------------------------------------------------------------------

#: Right-hand side of the primary Poisson model: indicators for 2025 and 2026, calendar-month
#: and municipality fixed effects (Sec. II.C).
PRIMARY_MODEL = "d2025 + d2026 + C(mes) + C(ibge)"

#: Bootstrap resamples and the seed of the random-number generator, so every run gives the
#: same intervals.
N_BOOTSTRAP = 10_000
SEED = 20261203

# --- Default folders ------------------------------------------------------------------------

#: The folder that holds this package, README.md and data/.
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = ROOT / "data" / "raw"
DEFAULT_EXTRACT_DIR = ROOT / "data" / "extracts"
DEFAULT_OUTPUT_DIR = ROOT / "outputs"
