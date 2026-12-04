"""The extracts in data/extracts/ and the rules that built them."""

import pandas as pd
import pytest

from sisagua_ecoli import sources
from sisagua_ecoli.config import DEFAULT_EXTRACT_DIR, DEFAULT_RAW_DIR
from sisagua_ecoli.data import probable_swap
from sisagua_ecoli.extract import content_sha256, place_keys

EXTRACT_CHECKSUMS = sources.read_checksums(DEFAULT_EXTRACT_DIR / "SHA256SUMS")


@pytest.mark.parametrize("name", sorted(EXTRACT_CHECKSUMS))
def test_extract_matches_its_published_checksum(name):
    assert content_sha256(DEFAULT_EXTRACT_DIR / name) == EXTRACT_CHECKSUMS[name]


def test_every_extract_has_a_checksum():
    assert {p.name for p in DEFAULT_EXTRACT_DIR.glob("*.csv.gz")} == set(EXTRACT_CHECKSUMS)


def test_every_official_file_has_a_checksum():
    published = sources.read_checksums(DEFAULT_RAW_DIR / "SHA256SUMS")
    assert set(published) == {f.name for f in sources.official_files()}


def test_place_keys_identify_addresses_without_revealing_them():
    records = pd.DataFrame({
        "CO_MUNICIPIO_IBGE": ["355030", "355030", "355030", "350010", "355030"],
        "NO_ENDERECO": ["Rua A, 10", "RUA A, 10", "Rua B, 5", "Rua A, 10", None],
        "NO_LOCAL": ["Escola", "ESCOLA", "Escola", "Escola", "Escola"],
    })
    keys = place_keys(records)
    assert keys[0] == keys[1]  # the same address, written in other case
    assert keys[0] != keys[2]  # another street
    assert keys[0] != keys[3]  # the same street in another municipality
    assert keys[4] == ""  # no address, no key
    assert all(len(k) == 10 and "Rua" not in k for k in keys[:4])


def test_probable_swaps_have_8_or_more_analyses_and_more_presences_than_absences():
    rows = pd.DataFrame({"n_anal": [8, 8, 7, 100], "n_pres": [5, 4, 7, 2]})
    assert probable_swap(rows).tolist() == [True, False, False, False]
