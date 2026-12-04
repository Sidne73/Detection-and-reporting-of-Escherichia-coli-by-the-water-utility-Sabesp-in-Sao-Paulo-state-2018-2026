"""Build the E. coli extracts from the official SISAGUA zip files (Sec. II.A of the paper).

The official files hold every monitored parameter (turbidity, chlorine, coliforms, ...) of
every provider in Brazil: about 3 GB of zip files. Each file is read once, as a stream, and
only its E. coli lines are kept. Three kinds of extract are written to ``data/extracts/``
(gzip-compressed CSV, UTF-8):

controle_ecoli_agg_<year>.csv.gz
    Self-monitoring: the E. coli analyses, presences and absences that every provider in
    Brazil reported, summed per provider, supply system, month and type of monitoring point.
vigilancia_ecoli_SP_<year>.csv.gz
    Surveillance by the health departments in Sao Paulo state: one row per E. coli sample.
fora_padrao_sabesp_ecoli.csv.gz
    Sabesp's E. coli samples outside the standard: one row per sample, with every published
    column except the location of the sampling point (street address, place name and
    coordinates), which is replaced by a pseudonymous key, ``place``.

``data/extracts/SHA256SUMS`` holds the checksums of the contents of the extracts published with
this release; ``python -m sisagua_ecoli verify`` compares rebuilt extracts with them. Building
all extracts takes about ten minutes on a laptop.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import logging
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import sources
from .config import YEARS
from .data import CONTROLE_FILE, RECORDS_FILE, VIGILANCIA_FILE, ascii_upper

log = logging.getLogger(__name__)

#: Every E. coli line of the official files names the parameter "Escherichia coli".
ECOLI = "Escherichia"

#: The official column names (they changed between 2017 and 2018) and the names used here.
CONTROLE_COLUMNS = {
    "SG_UF": "uf", "UF": "uf",
    "CO_MUNICIPIO_IBGE": "ibge", "Código IBGE": "ibge",
    "NO_MUNICIPIO": "municipio", "Município": "municipio",
    "SG_INSTITUICAO": "sigla", "Sigla da Instituição": "sigla",
    "NO_INSTITUICAO": "instituicao", "Nome da Instituição": "instituicao",
    "TP_ABASTECIMENTO": "tipo_forma", "Tipo da Forma de Abastecimento": "tipo_forma",
    "NU_SOLUCAO_ABASTECIMENTO": "cod_forma", "Código Forma de abastecimento": "cod_forma",
    "NU_ANO": "ano", "Ano de referência": "ano",
    "NU_MES": "mes", "Mês de referência": "mes",
    "TP_PONTO_COLETA": "ponto", "Ponto de Monitoramento": "ponto",
    "PARAMETRO": "parametro", "Parâmetro": "parametro",
    "CAMPO": "campo", "Campo": "campo",
    "VALOR": "valor", "Valor": "valor",
}
VIGILANCIA_COLUMNS = {
    "SG_UF": "uf", "CO_MUNICIPIO_IBGE": "ibge", "NO_MUNICIPIO": "municipio",
    "TP_ABASTECIMENTO": "tipo_forma", "NU_SOLUCAO_ABASTECIMENTO": "cod_forma",
    "NU_ANO": "ano", "NU_MES": "mes", "DT_COLETA": "dt_coleta",
    "TP_MOTIVO_COLETA": "motivo", "TP_PROCEDENCIA_COLETA": "procedencia",
    "TP_PONTO_COLETA": "ponto_coleta", "PARAMETRO": "parametro", "RESULTADO": "resultado",
}

#: The self-monitoring counts are summed over these columns.
CONTROLE_KEYS = ["ano", "mes", "uf", "ibge", "municipio", "sigla", "instituicao", "tipo_forma",
                 "cod_forma", "ponto"]

#: Columns of the records of samples outside the standard that locate the sampling point.
LOCATION_COLUMNS = ("NO_LOCAL", "NO_ENDERECO", "LATITUDE", "LONGIDADE")


# --- Reading the official files ---------------------------------------------------------------

def _csv_member(archive: zipfile.ZipFile) -> zipfile.ZipInfo:
    members = [m for m in archive.infolist() if m.filename.lower().endswith(".csv")]
    if len(members) != 1:
        raise ValueError(f"{archive.filename}: expected one CSV file, found {len(members)}")
    return members[0]


def filter_lines(zip_path: Path, out_csv: Path, needle: str = ECOLI) -> tuple[int, int]:
    """Copy the header and every line that contains ``needle`` from the CSV file inside
    ``zip_path`` to ``out_csv`` (UTF-8). Returns the numbers of lines read and kept."""
    n_read = n_kept = 0
    with zipfile.ZipFile(zip_path) as archive, archive.open(_csv_member(archive)) as raw, \
            open(out_csv, "w", encoding="utf-8", newline="") as out:
        lines = io.TextIOWrapper(raw, encoding="latin-1", newline="")
        out.write(lines.readline())
        for line in lines:
            n_read += 1
            if needle in line:
                out.write(line)
                n_kept += 1
    return n_read, n_kept


def _strip(df: pd.DataFrame) -> pd.DataFrame:
    """Remove spaces around every text value."""
    for column in df.columns:
        if pd.api.types.is_object_dtype(df[column]) or pd.api.types.is_string_dtype(df[column]):
            df[column] = df[column].str.strip()
    return df


def monitoring_point(label: pd.Series) -> pd.Series:
    """OUTLET for the treatment outlet (saída do tratamento), DIST for the distribution network
    and points of consumption, OTHER otherwise."""
    u = label.fillna("").str.upper()
    point = np.where(u.str.contains("SA[IÍ]DA", regex=True), "OUTLET",
                     np.where(u.str.contains("DISTRIBUI|CONSUMO", regex=True), "DIST", "OTHER"))
    return pd.Series(point, index=label.index)


def count_field(label: pd.Series) -> pd.Series:
    """Which count a self-monitoring row holds: analyses, presences or absences."""
    u = label.fillna("").str.lower()
    field = np.where(u.str.contains("analisad"), "n_anal",
                     np.where(u.str.contains("presen"), "n_pres",
                              np.where(u.str.contains("aus[eê]n", regex=True), "n_aus", "other")))
    return pd.Series(field, index=label.index)


def is_sabesp(acronym: pd.Series, name: pd.Series) -> pd.Series:
    """A provider is Sabesp if its acronym contains SABESP or its name contains "Saneamento
    Básico do Estado de São Paulo" (written without accents in the files)."""
    return (acronym.fillna("").str.upper().str.contains("SABESP")
            | name.fillna("").str.upper().str.contains("SANEAMENTO BASICO DO ESTADO DE SAO PAULO"))


# --- The three extracts -----------------------------------------------------------------------

def aggregate_controle(filtered_csv: Path, chunksize: int = 1_000_000) -> pd.DataFrame:
    """Sum the E. coli counts of the self-monitoring file per provider, supply system, month
    and type of monitoring point."""
    header = pd.read_csv(filtered_csv, sep=";", nrows=0, encoding="utf-8").columns
    usecols = [c for c in header if c.strip() in CONTROLE_COLUMNS]
    parts = []
    for chunk in pd.read_csv(filtered_csv, sep=";", usecols=usecols, dtype=str, encoding="utf-8",
                             chunksize=chunksize):
        chunk.columns = [CONTROLE_COLUMNS[c.strip()] for c in chunk.columns]
        chunk = _strip(chunk)
        chunk = chunk[chunk["parametro"].str.contains(ECOLI, na=False)].copy()
        chunk["ponto"] = monitoring_point(chunk["ponto"])
        chunk["campo"] = count_field(chunk["campo"])
        chunk["valor"] = pd.to_numeric(chunk["valor"].str.replace(",", ".", regex=False), errors="coerce")
        for key in CONTROLE_KEYS:
            chunk[key] = chunk[key].fillna("")
        parts.append(chunk.groupby(CONTROLE_KEYS + ["campo"], sort=False)["valor"].sum())
    totals = pd.concat(parts).groupby(level=list(range(len(CONTROLE_KEYS) + 1))).sum()
    df = totals.unstack("campo").reset_index()
    for count in ("n_anal", "n_pres", "n_aus"):
        if count not in df:
            df[count] = np.nan
    df["ano"] = pd.to_numeric(df["ano"], errors="coerce").astype("Int64")
    df["mes"] = pd.to_numeric(df["mes"], errors="coerce").astype("Int64")
    df["sabesp"] = is_sabesp(df["sigla"], df["instituicao"])
    return df[CONTROLE_KEYS + ["n_anal", "n_pres", "n_aus", "sabesp"]]


def read_vigilancia(filtered_csv: Path, chunksize: int = 1_000_000) -> pd.DataFrame:
    """The E. coli samples of the surveillance file, with ``pos`` (presence) and ``neg``
    (absence) flags; samples with any other result have both flags false."""
    header = pd.read_csv(filtered_csv, sep=";", nrows=0, encoding="utf-8").columns
    usecols = [c for c in header if c.strip() in VIGILANCIA_COLUMNS]
    parts = []
    for chunk in pd.read_csv(filtered_csv, sep=";", usecols=usecols, dtype=str, encoding="utf-8",
                             chunksize=chunksize):
        chunk.columns = [VIGILANCIA_COLUMNS[c.strip()] for c in chunk.columns]
        chunk = _strip(chunk)
        chunk = chunk[chunk["parametro"].str.contains(ECOLI, na=False)].drop(columns="parametro")
        result = chunk["resultado"].fillna("").str.upper()
        chunk["pos"] = result.str.startswith("PRESEN")  # PRESENTE / PRESENÇA
        chunk["neg"] = result.str.startswith("AUSEN")  # AUSENTE / AUSÊNCIA
        parts.append(chunk)
    df = pd.concat(parts, ignore_index=True)
    df["ano"] = pd.to_numeric(df["ano"], errors="coerce").astype("Int64")
    df["mes"] = pd.to_numeric(df["mes"], errors="coerce").astype("Int64")
    return df


def place_keys(records: pd.DataFrame) -> pd.Series:
    """A pseudonymous key for the sampling point of each record.

    The key is the first 10 hexadecimal digits of the SHA-1 hash of "municipality code | street
    address | place name" (upper case, without accents), so two records share a key exactly
    when they share an address. Records without an address get an empty key.
    """
    ibge = records.CO_MUNICIPIO_IBGE.str.strip().str.replace(r"\.0$", "", regex=True)
    address = ascii_upper(records.NO_ENDERECO).str.strip()
    location = ibge + "|" + address + "|" + ascii_upper(records.NO_LOCAL).str.strip()
    keys = location.map(lambda text: hashlib.sha1(text.encode("utf-8")).hexdigest()[:10])
    has_address = address != ""
    if location[has_address].nunique() != keys[has_address].nunique():
        raise ValueError("two different addresses received the same place key")
    return keys.where(has_address, "")


def extract_records(zip_path: Path) -> pd.DataFrame:
    """Sabesp's E. coli records from the file of samples outside the standard, with the
    location of each sampling point replaced by a pseudonymous key (see :func:`place_keys`)."""
    rows, n_read = [], 0
    with zipfile.ZipFile(zip_path) as archive, archive.open(_csv_member(archive)) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="latin-1", newline=""), delimiter=";")
        header = [h.strip() for h in next(reader)]
        i_param, i_acronym, i_name = (header.index(c) for c in ("PARAMETRO", "SG_INSTITUICAO", "NO_INSTITUICAO"))
        for row in reader:
            n_read += 1
            if len(row) != len(header) or ECOLI not in row[i_param]:
                continue
            if ("SABESP" in row[i_acronym].upper()
                    or "SANEAMENTO BASICO DO ESTADO DE SAO PAULO" in row[i_name].upper()):
                rows.append([value.strip() for value in row])
    log.info("%s: %s records read, %s Sabesp E. coli records kept", zip_path.name, f"{n_read:,}", f"{len(rows):,}")
    # Pass the records through CSV once, so that empty values are read as missing, as the analysis reads them.
    text = pd.DataFrame(rows, columns=header).to_csv(index=False)
    records = pd.read_csv(io.StringIO(text), dtype=str)
    position = records.columns.get_loc("NO_LOCAL")
    keys = place_keys(records)
    records = records.drop(columns=list(LOCATION_COLUMNS))
    records.insert(position, "place", keys)
    return records


# --- Writing ----------------------------------------------------------------------------------

def write_csv_gz(df: pd.DataFrame, path: Path) -> None:
    """Write a gzip-compressed CSV whose contents do not depend on the system or the time:
    lines end in "\\n" everywhere, and the gzip header carries no time stamp."""
    df.to_csv(path, index=False, lineterminator="\n", compression={"method": "gzip", "mtime": 0})


def content_sha256(path: Path) -> str:
    """SHA-256 checksum of the decompressed contents of a .gz file.

    The checksum of the contents, rather than of the compressed file, does not depend on the
    compression library, which differs between systems.
    """
    with gzip.open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def write_checksums(extract_dir: Path) -> Path:
    """Write ``SHA256SUMS`` with the content checksum of every extract.

    Used once, to publish the checksums of the extracts of a release; :func:`build` does not
    call it, so rebuilt extracts are always compared with the published checksums.
    """
    lines = [f"{content_sha256(p)}  {p.name}" for p in sorted(extract_dir.glob("*.csv.gz"))]
    path = extract_dir / "SHA256SUMS"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return path


def _require(raw_dir: Path, official: sources.OfficialFile) -> Path:
    local = sources.find_raw(raw_dir, official)
    if local is None:
        raise FileNotFoundError(f"{official.name} is not in {raw_dir}; "
                                f"download it with: python -m sisagua_ecoli download")
    return local


def build(raw_dir: Path, extract_dir: Path, years: tuple[int, ...] = YEARS) -> None:
    """Write every extract from the official files in ``raw_dir``."""
    extract_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        filtered = Path(tmp) / "ecoli_lines.csv"
        for year in years:
            n_read, n_kept = filter_lines(_require(raw_dir, sources.controle_file(year)), filtered)
            write_csv_gz(aggregate_controle(filtered), extract_dir / CONTROLE_FILE.format(year=year))
            log.info("self-monitoring %d: %s lines read, %s E. coli lines", year, f"{n_read:,}", f"{n_kept:,}")

            n_read, n_kept = filter_lines(_require(raw_dir, sources.vigilancia_file(year)), filtered)
            samples = read_vigilancia(filtered)
            samples = samples[samples.uf == "SP"]
            write_csv_gz(samples, extract_dir / VIGILANCIA_FILE.format(year=year))
            log.info("surveillance %d: %s lines read, %s E. coli samples in Sao Paulo state",
                     year, f"{n_read:,}", f"{len(samples):,}")
    write_csv_gz(extract_records(_require(raw_dir, sources.FORA_PADRAO_FILE)), extract_dir / RECORDS_FILE)
    log.info("extracts written to %s", extract_dir)
