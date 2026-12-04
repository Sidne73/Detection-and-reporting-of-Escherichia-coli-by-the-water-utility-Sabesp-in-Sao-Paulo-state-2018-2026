"""The analysis, run from the extracts, reproduces the files in outputs/ (about half a minute).

The numbers of the paper (numbers.tex) and its tables must be identical, character for
character. The intermediate results in outputs/results/ must agree to a relative tolerance of
1e-6, so that a different version of a numerical library, which can change the last digits of
a floating-point number, does not fail the test. The figures are not drawn (they need LaTeX).
Running the analysis also re-checks every statement of the paper that depends on the data.
"""

import json

import pandas as pd
import pytest

from sisagua_ecoli.analysis import run
from sisagua_ecoli.config import DEFAULT_EXTRACT_DIR, DEFAULT_OUTPUT_DIR

TABLES = ["table1_annual.tex", "table2_surveillance.tex", "table3_robustness.tex"]
RESULTS = sorted(p.name for p in (DEFAULT_OUTPUT_DIR / "results").glob("*.csv"))


@pytest.fixture(scope="module")
def fresh(tmp_path_factory):
    out = tmp_path_factory.mktemp("outputs")
    run(DEFAULT_EXTRACT_DIR, out, with_figures=False)
    return out


def test_numbers_of_the_paper(fresh):
    assert (fresh / "numbers.tex").read_text(encoding="utf-8") == \
        (DEFAULT_OUTPUT_DIR / "numbers.tex").read_text(encoding="utf-8")


@pytest.mark.parametrize("name", TABLES)
def test_tables(fresh, name):
    assert (fresh / "tables" / name).read_text(encoding="utf-8") == \
        (DEFAULT_OUTPUT_DIR / "tables" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", RESULTS)
def test_intermediate_results(fresh, name):
    pd.testing.assert_frame_equal(pd.read_csv(fresh / "results" / name),
                                  pd.read_csv(DEFAULT_OUTPUT_DIR / "results" / name), rtol=1e-6)


def test_pooled_surveillance_ratios(fresh):
    new = json.loads((fresh / "results" / "surveillance_pooled.json").read_text(encoding="utf-8"))
    published = json.loads((DEFAULT_OUTPUT_DIR / "results" / "surveillance_pooled.json").read_text(encoding="utf-8"))
    assert new.keys() == published.keys()
    for group in published:
        assert new[group] == pytest.approx(published[group], rel=1e-6)
