"""The official SISAGUA files: their names, download addresses and checksums.

Brazil's Ministry of Health publishes three SISAGUA datasets on the federal open-data portal
(dados.gov.br), under a Creative Commons Attribution licence. The files are zip archives,
each holding one CSV file:

    controle_mensal_parametros_basicos_<year>_csv.zip   providers' self-monitoring, monthly counts
    vigilancia_parametros_basicos_<year>_csv.zip        health-department surveillance, one row per sample
    controle_mensal_amostras_fora_padrao_csv.zip        providers' samples outside the standard, one row each

The files used in the paper were downloaded on 3 December 2026; their SHA-256 checksums are in
``data/raw/SHA256SUMS``. The Ministry updates the files of the current year every month, and
the file of samples outside the standard holds every year, so a file downloaded later may
differ from the one used: ``verify`` tells which files still match.
"""

from __future__ import annotations

import hashlib
import logging
import re
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .config import YEARS

log = logging.getLogger(__name__)

#: Where dados.gov.br points to for the SISAGUA files.
BASE_URL = "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SISAGUA/"

#: Pages of the three datasets on dados.gov.br.
DATASET_PAGES = {
    "controle": "https://dados.gov.br/dados/conjuntos-dados/sisagua-controle-mensal-parametros-basicos",
    "vigilancia": "https://dados.gov.br/dados/conjuntos-dados/sisagua-vigilancia-parametros-basicos1",
    "fora_padrao": "https://dados.gov.br/dados/conjuntos-dados/sisagua-controle-mensal-amostras-fora-do-padrao1",
}


@dataclass(frozen=True)
class OfficialFile:
    """One official zip file."""

    dataset: str  # "controle", "vigilancia" or "fora_padrao"
    name: str  # file name as published, e.g. "vigilancia_parametros_basicos_2025_csv.zip"
    year: int | None = None  # None for the single file of samples outside the standard

    @property
    def url(self) -> str:
        return BASE_URL + self.name


def controle_file(year: int) -> OfficialFile:
    return OfficialFile("controle", f"controle_mensal_parametros_basicos_{year}_csv.zip", year)


def vigilancia_file(year: int) -> OfficialFile:
    return OfficialFile("vigilancia", f"vigilancia_parametros_basicos_{year}_csv.zip", year)


FORA_PADRAO_FILE = OfficialFile("fora_padrao", "controle_mensal_amostras_fora_padrao_csv.zip")


def official_files() -> list[OfficialFile]:
    """All the official files the analysis uses (27 files, about 3.1 GB)."""
    return [controle_file(y) for y in YEARS] + [vigilancia_file(y) for y in YEARS] + [FORA_PADRAO_FILE]


def find_raw(raw_dir: Path, official: OfficialFile) -> Path | None:
    """Return the local copy of an official file, or None.

    Browsers rename repeated downloads ("name(3).zip" or "name (3).zip"); such names are
    accepted too.
    """
    exact = raw_dir / official.name
    if exact.exists():
        return exact
    stem = official.name.removesuffix(".zip")
    pattern = re.compile(re.escape(stem) + r" ?\(\d+\)\.zip")
    matches = sorted(p for p in raw_dir.glob(stem + "*.zip") if pattern.fullmatch(p.name))
    return matches[0] if matches else None


def download(official: OfficialFile, raw_dir: Path) -> Path:
    """Download an official file into raw_dir, unless a copy is already there."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    local = find_raw(raw_dir, official)
    if local is not None:
        log.info("already present: %s", local.name)
        return local
    dest = raw_dir / official.name
    partial = dest.with_name(dest.name + ".part")
    log.info("downloading %s", official.url)
    with urllib.request.urlopen(official.url) as response, open(partial, "wb") as out:
        shutil.copyfileobj(response, out, length=1 << 20)
    partial.replace(dest)
    return dest


def sha256(path: Path) -> str:
    """SHA-256 checksum of a file, as hexadecimal text."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_checksums(path: Path) -> dict[str, str]:
    """Read a checksum file in the format of sha256sum: "<checksum>  <file name>" per line."""
    sums = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            checksum, name = line.split(maxsplit=1)
            sums[name.strip().lstrip("*")] = checksum
    return sums
