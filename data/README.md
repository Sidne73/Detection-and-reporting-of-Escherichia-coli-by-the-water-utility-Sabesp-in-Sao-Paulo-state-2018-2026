# Data

All data come from SISAGUA (*Sistema de Informação de Vigilância da Qualidade da Água para
Consumo Humano*), the information system on drinking-water quality of Brazil's Ministry of
Health (*Ministério da Saúde*).

- `raw/` is where the official files go. They are not included (3.1 GB); `raw/SHA256SUMS`
  holds the checksums of the files used in the paper.
- `extracts/` holds the *E. coli* rows of those files (47 MB), from which the analysis runs.

## Sources

Three SISAGUA datasets on Brazil's federal open-data portal, dados.gov.br:

| Dataset | What it holds |
|---|---|
| [Controle mensal – parâmetros básicos](https://dados.gov.br/dados/conjuntos-dados/sisagua-controle-mensal-parametros-basicos) | The providers' self-monitoring: for each parameter, supply system, month and monitoring point, the numbers of analyses, presences and absences. One file per year. |
| [Vigilância – parâmetros básicos](https://dados.gov.br/dados/conjuntos-dados/sisagua-vigilancia-parametros-basicos1) | Surveillance by the health departments: one row per sample and parameter. One file per year. |
| [Controle mensal – amostras fora do padrão](https://dados.gov.br/dados/conjuntos-dados/sisagua-controle-mensal-amostras-fora-do-padrao1) | The providers' samples outside the standard: one row per sample, with the action taken. One file for all years. |

**Licence.** The three datasets are published under a Creative Commons Attribution (CC BY)
licence, as each page above states. The extracts in `extracts/` are derived from them and are
redistributed under the same licence. When you use them, attribute the source:
*Ministério da Saúde, SISAGUA, dados.gov.br.*

## The official files

The 27 zip files used in the paper were downloaded on 3 December 2026 from
`https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SISAGUA/<file name>`, the address that
dados.gov.br links to. Each holds one CSV file (Latin-1 encoding, separated by `;`).

| File | Size (bytes) |
|---|--:|
| `controle_mensal_parametros_basicos_2014_csv.zip` | 39,506,123 |
| `controle_mensal_parametros_basicos_2015_csv.zip` | 54,722,227 |
| `controle_mensal_parametros_basicos_2016_csv.zip` | 66,023,538 |
| `controle_mensal_parametros_basicos_2017_csv.zip` | 91,167,235 |
| `controle_mensal_parametros_basicos_2018_csv.zip` | 103,958,551 |
| `controle_mensal_parametros_basicos_2019_csv.zip` | 107,439,454 |
| `controle_mensal_parametros_basicos_2020_csv.zip` | 108,113,301 |
| `controle_mensal_parametros_basicos_2021_csv.zip` | 107,149,269 |
| `controle_mensal_parametros_basicos_2022_csv.zip` | 111,114,246 |
| `controle_mensal_parametros_basicos_2023_csv.zip` | 129,634,228 |
| `controle_mensal_parametros_basicos_2024_csv.zip` | 139,154,404 |
| `controle_mensal_parametros_basicos_2025_csv.zip` | 146,141,830 |
| `controle_mensal_parametros_basicos_2026_csv.zip` | 119,993,098 |
| `vigilancia_parametros_basicos_2014_csv.zip` | 85,434,855 |
| `vigilancia_parametros_basicos_2015_csv.zip` | 96,635,454 |
| `vigilancia_parametros_basicos_2016_csv.zip` | 97,398,347 |
| `vigilancia_parametros_basicos_2017_csv.zip` | 110,108,403 |
| `vigilancia_parametros_basicos_2018_csv.zip` | 119,865,386 |
| `vigilancia_parametros_basicos_2019_csv.zip` | 131,476,141 |
| `vigilancia_parametros_basicos_2020_csv.zip` | 108,887,742 |
| `vigilancia_parametros_basicos_2021_csv.zip` | 132,355,199 |
| `vigilancia_parametros_basicos_2022_csv.zip` | 148,297,063 |
| `vigilancia_parametros_basicos_2023_csv.zip` | 196,900,291 |
| `vigilancia_parametros_basicos_2024_csv.zip` | 203,198,980 |
| `vigilancia_parametros_basicos_2025_csv.zip` | 212,186,809 |
| `vigilancia_parametros_basicos_2026_csv.zip` | 171,067,859 |
| `controle_mensal_amostras_fora_padrao_csv.zip` | 45,881,826 |

Their SHA-256 checksums are in `raw/SHA256SUMS`. `python -m sisagua_ecoli download` fetches the
files into `raw/`; `python -m sisagua_ecoli verify` compares them with the checksums.

**The files change.** The Ministry updates the files of the current year every month, and the
file of samples outside the standard holds every year. A file downloaded after 3 December 2026
can therefore differ from the one used in the paper; `verify` says which files still match.
The paper's window, January to October, holds the months of 2026 that had been published on
that date.

## The extracts

The extracts are gzip-compressed CSV files (UTF-8, separated by commas, with a header row),
written by `python -m sisagua_ecoli extract` (code: `sisagua_ecoli/extract.py`). Each official
file is read once, as a stream, and only its *E. coli* lines are kept. `extracts/SHA256SUMS`
holds the SHA-256 checksum of the *decompressed* contents of each extract, which does not depend
on the compression library.

Values are as published, with surrounding spaces removed. For example, the CNPJ numbers in the
records carry a trailing `.0`, as in the official file.

### `controle_ecoli_agg_<year>.csv.gz`: self-monitoring, 2014–2026

The *E. coli* counts that every provider in Brazil reported, summed per provider, supply
system, month and type of monitoring point (4,759,466 rows in all).

| Column | Meaning |
|---|---|
| `ano`, `mes` | Year and month of reference. |
| `uf` | State (`SP` is São Paulo). |
| `ibge` | IBGE code of the municipality (6 digits). |
| `municipio` | Municipality. |
| `sigla`, `instituicao` | Acronym and name of the provider. |
| `tipo_forma` | Type of supply: `SAA`, piped supply system (*sistema de abastecimento de água*); `SAC`, collective alternative supply (*solução alternativa coletiva*). |
| `cod_forma` | Code of the supply system. |
| `ponto` | Monitoring point: `DIST`, the distribution network and points of consumption; `OUTLET`, the outlet of treatment. |
| `n_anal`, `n_pres`, `n_aus` | Analyses, presences and absences of *E. coli*. |
| `sabesp` | Whether the provider is Sabesp: its acronym contains `SABESP` or its name contains `SANEAMENTO BASICO DO ESTADO DE SAO PAULO`. |

### `vigilancia_ecoli_SP_<year>.csv.gz`: surveillance in São Paulo state, 2014–2026

One row per *E. coli* sample of the health departments' surveillance in São Paulo state
(891,714 rows in all).

| Column | Meaning |
|---|---|
| `uf`, `municipio`, `ibge` | State, municipality and its IBGE code. |
| `motivo` | Reason for sampling: `Rotina` (routine), `Surto` (outbreak), `Denúncia` (complaint), `Desastre` (disaster). |
| `tipo_forma`, `cod_forma` | Type and code of the supply, as above; also `SAI` (individual alternative supply) and `CARRO-PIPA` (water truck). |
| `ano`, `mes`, `dt_coleta` | Year, month and date of sampling. |
| `procedencia` | Origin of the sample: `SISTEMA DE DISTRIBUIÇÃO` (distribution system), `INTRA-DOMICILIAR / INTRA-PREDIAL` (inside buildings), `SOLUÇÃO ALTERNATIVA` (alternative supply), `ESTAÇÃO DE TRATAMENTO DE ÁGUA` (treatment plant), `PONTO DE CAPTAÇÃO(...)` (abstraction point), `CARRO-PIPA`. |
| `ponto_coleta` | Sampling point, for example `Cavalete/Hidrômetro` (the consumer connection, at the water meter). |
| `resultado` | `PRESENTE` or `AUSENTE`. |
| `pos`, `neg` | Whether *E. coli* was present; whether it was absent. |

The provider that operates each supply system is not in this file; the analysis takes it
from the self-monitoring file, by supply-system code and year.

### `fora_padrao_sabesp_ecoli.csv.gz`: Sabesp's *E. coli* positives, 2014–2026

One row per sample of Sabesp in which *E. coli* was present (728 rows), from the file of samples
outside the standard, with the official column names (the dataset page documents them). The
analysis uses `NO_MUNICIPIO`, `CO_MUNICIPIO_IBGE`, `NU_ANO`, `NU_MES`, `DT_COLETA` (date of
sampling), `AREA`, `RESULTADO` and `PROVIDENCIA_CONTROLE` (the action taken, in free text).

Every published column is kept except the four that locate the sampling point: `NO_LOCAL`
(place name), `NO_ENDERECO` (street address), `LATITUDE` and `LONGIDADE` (coordinates, the
latter so spelled in the official file). In their place, the column `place` holds a pseudonymous
key: the first 10 hexadecimal digits of the SHA-1 hash of

    <IBGE code>|<street address>|<place name>

in upper case without accents. Two records share a key exactly when they share an address, so
the key shows repeated positives at the same place (Sec. III.E of the paper). Records without
an address (3 of them) have no key. The key avoids republishing addresses that the analysis
does not need; it does not hide them, since anyone with the official file can recompute it
(`sisagua_ecoli.extract.place_keys`).
