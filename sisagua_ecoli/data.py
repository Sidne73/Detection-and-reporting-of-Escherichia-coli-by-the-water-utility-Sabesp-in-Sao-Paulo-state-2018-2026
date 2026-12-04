"""Load the extracts and select the observations the analysis uses (Sec. II.A of the paper).

The extracts are written by :mod:`sisagua_ecoli.extract` from the official files; their
columns are described in ``data/README.md``:

    controle_ecoli_agg_<year>.csv.gz    self-monitoring counts of every provider in Brazil
    vigilancia_ecoli_SP_<year>.csv.gz   health-department surveillance samples, Sao Paulo state
    fora_padrao_sabesp_ecoli.csv.gz     Sabesp's records of its samples outside the standard

Of the providers' self-monitoring, the analysis keeps the analyses made in the distribution
network (which includes the points of consumption) of piped supply systems (SAA), and drops
rows that are probably swapped entries of presences and absences.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import YEARS

CONTROLE_FILE = "controle_ecoli_agg_{year}.csv.gz"
VIGILANCIA_FILE = "vigilancia_ecoli_SP_{year}.csv.gz"
RECORDS_FILE = "fora_padrao_sabesp_ecoli.csv.gz"


def ascii_upper(text: pd.Series) -> pd.Series:
    """Upper-case text without accents, so that "Sao Jose" and "São José" compare equal."""
    return (text.fillna("").str.upper().str.normalize("NFKD")
            .str.encode("ascii", "ignore").str.decode("ascii"))


def _drop_decimal(codes: pd.Series) -> pd.Series:
    """Codes such as IBGE municipality codes, without the ".0" that some files append."""
    return codes.str.replace(r"\.0$", "", regex=True)


def load_controle(extract_dir: Path) -> pd.DataFrame:
    """Self-monitoring counts of every provider, one row per provider, supply system, month and
    type of monitoring point."""
    files = [extract_dir / CONTROLE_FILE.format(year=year) for year in YEARS]
    text_columns = {"ibge": str, "cod_forma": str, "sigla": str, "uf": str}
    c = pd.concat([pd.read_csv(f, dtype=text_columns) for f in files], ignore_index=True)
    c["ibge"] = _drop_decimal(c.ibge)
    c["sigla"] = c.sigla.fillna("").str.strip().str.upper()
    c["sabesp"] = c.sabesp.astype(str).str.lower().eq("true")
    for column in ("ano", "mes"):
        c[column] = c[column].astype(int)
    return c


def load_vigilancia(extract_dir: Path) -> pd.DataFrame:
    """Surveillance samples analysed for E. coli in Sao Paulo state, one row per sample."""
    files = [extract_dir / VIGILANCIA_FILE.format(year=year) for year in YEARS]
    v = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    v["ibge"] = _drop_decimal(v.ibge)
    for column in ("ano", "mes"):
        v[column] = v[column].astype(int)
    for column in ("pos", "neg"):
        v[column] = v[column].str.lower().eq("true")
    return v


def load_records(extract_dir: Path) -> pd.DataFrame:
    """Sabesp's E. coli samples outside the standard, one row per sample, with the action the
    provider recorded (column PROVIDENCIA_CONTROLE)."""
    r = pd.read_csv(extract_dir / RECORDS_FILE, dtype=str)
    r["ano"] = r.NU_ANO.astype(int)
    r["mes"] = r.NU_MES.astype(int)
    r["ibge"] = _drop_decimal(r.CO_MUNICIPIO_IBGE.str.strip())
    r["dt"] = pd.to_datetime(r.DT_COLETA.str[:10], format="%Y/%m/%d", errors="coerce")
    r["place"] = r.place.fillna("")  # empty when the record has no address
    if not r.RESULTADO.str.upper().str.startswith("PRESEN").all():
        raise ValueError(f"{RECORDS_FILE}: every E. coli sample outside the standard should be a presence")
    return r


def probable_swap(rows: pd.DataFrame) -> pd.Series:
    """Rows in which presences exceed half of eight or more analyses.

    Such rows are probably swapped entries of presences and absences (for example the city of
    Sao Paulo in March 2015: 893 presences in 896 analyses); they are dropped for every provider.
    """
    return (rows.n_anal >= 8) & (rows.n_pres / rows.n_anal > 0.5)


@dataclass(frozen=True)
class StudyData:
    """The inputs of the analysis.

    Attributes:
        controle: every self-monitoring row (all providers, points and supply types).
        network: distribution-network rows with at least one analysis, every supply type,
            with the column ``swap`` (see :func:`probable_swap`).
        dist: the rows analysed: piped supply systems (SAA) of ``network``, without the
            probable swaps.
        sabesp: Sabesp's rows of ``dist``.
        vigilancia: surveillance samples, Sao Paulo state.
        records: Sabesp's records of samples outside the standard.
    """

    controle: pd.DataFrame
    network: pd.DataFrame
    dist: pd.DataFrame
    sabesp: pd.DataFrame
    vigilancia: pd.DataFrame
    records: pd.DataFrame


def load(extract_dir: Path) -> StudyData:
    """Read the extracts and select the rows the analysis uses."""
    controle = load_controle(extract_dir)
    network = controle[(controle.ponto == "DIST") & controle.n_anal.notna() & (controle.n_anal > 0)].copy()
    network["swap"] = probable_swap(network)
    dist = network[(network.tipo_forma == "SAA") & ~network.swap]
    return StudyData(
        controle=controle,
        network=network,
        dist=dist,
        sabesp=dist[dist.sabesp].copy(),
        vigilancia=load_vigilancia(extract_dir),
        records=load_records(extract_dir),
    )
