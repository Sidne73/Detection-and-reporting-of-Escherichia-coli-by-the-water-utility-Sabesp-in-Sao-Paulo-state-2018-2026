# Publishing a release on GitHub and Zenodo

A checklist for the author. None of it is needed to run the code.

Each GitHub release of this repository is archived by Zenodo, which gives it a DOI. Zenodo
takes the metadata of the record from `.zenodo.json`: the title, the creator with ORCID and
affiliation, the description, the licence, the keywords and the three source datasets.
`CITATION.cff` gives the same citation to GitHub's "Cite this repository".

## 1. Put the repository on GitHub

On github.com, create an empty **public** repository (Zenodo lists only public repositories),
for example `sisagua-sabesp-ecoli`, without a README, licence or `.gitignore`: this folder has
them. Then, from this folder, with your GitHub user name in place of `<user>`:

```powershell
git remote add origin https://github.com/<user>/sisagua-sabesp-ecoli.git
git push -u origin main
```

## 2. Switch on the Zenodo integration

On zenodo.org, open the GitHub page of your account (zenodo.org/account/settings/github/),
connect your GitHub account if asked, click "Sync now" and switch the repository on. Do this
before step 4: Zenodo archives only the releases made after the switch is on.

## 3. Check the release

```powershell
python -m pytest
```

All 74 tests must pass. If the official files are in `data/raw/`, also run
`python -m sisagua_ecoli verify`.

If you publish on a later day than 3 December 2026, change `date-released` in `CITATION.cff`
and the date in `CHANGELOG.md`, then commit and push:

```powershell
git commit -am "Set the release date"
git push
```

## 4. Make the release

On GitHub: "Releases", "Draft a new release". Tag: `v1.0.0`, created from `main` when you
publish. Title: `1.0.0`. Description: the 1.0.0 section of `CHANGELOG.md`. Then "Publish
release".

Within a few minutes, Zenodo archives the zip that GitHub makes of the tagged commit (about
49 MB, every file of the repository) and gives it two DOIs: one for version 1.0.0, and a
*concept* DOI that always resolves to the latest version. The record appears on the GitHub page
of your Zenodo account and under "My dashboard".

If that page reports an error instead, correct the cause (usually `.zenodo.json`), commit and
push, delete the release and its tag on GitHub, and make the release again.

## 5. Complete the Zenodo record

`.zenodo.json` can give only one licence (MIT) and no funding outside Zenodo's list of awards.
On the record, click "Edit", add the following and publish again. The metadata of a published
record can change without a new version; its files cannot.

| Field | Value |
|---|---|
| Licenses | Add Creative Commons Attribution 4.0 International, for the extracts and outputs, which are derived from SISAGUA data under a CC BY licence (`LICENSE`, `data/README.md`). MIT stays, for the code. |
| Funding | Funder: Coordenação de Aperfeiçoamento de Pessoal de Nível Superior (CAPES). Award number 88887.142182/2025-00, added as a custom award if Zenodo does not list it. |

Check the other fields against `.zenodo.json`.

## 6. Put the DOI in the repository

The archived version 1.0.0 cannot change, so the DOI goes into the repository for the next
release. In a new commit on `main`, with the concept DOI in place of `10.5281/zenodo.N`:

- at the top of `README.md`, under the title, a badge:
  `[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.N.svg)](https://doi.org/10.5281/zenodo.N)`
- in `CITATION.cff`, the concept DOI on the `doi` line, without the `#` that comments it out.

## 7. Cite the release in the paper

In `main.tex`, the "Data and code availability" statement ends with "is available at
[repository URL]". Replace that with the address of the repository and a citation of the
release, for example "is available at \url{https://github.com/<user>/sisagua-sabesp-ecoli} and
archived on Zenodo~\cite{Code2026}", and add to `references.bib` the DOI of version 1.0.0 (not
the concept DOI, so that readers get exactly the code of the paper):

```bibtex
@misc{Code2026,
  author    = {Natzuka Junior, Sidney},
  title     = {Code and data for: Detection and reporting of {\textit{Escherichia coli}} by the water utility {Sabesp} in {S\~ao Paulo} state, {Brazil}, 2018--2026},
  year      = {2026},
  publisher = {Zenodo},
  version   = {1.0.0},
  doi       = {10.5281/zenodo.0000000},
}
```

Once medRxiv posts the preprint, add its DOI to the related works of the Zenodo record
("Is supplement to"; no new version needed), and to the `doi` line of the article in
`CITATION.cff`, for the next release.

## Later versions

Change the version in `.zenodo.json`, `CITATION.cff` (also `date-released`) and
`sisagua_ecoli/__init__.py`, describe the changes in `CHANGELOG.md`, commit, push and make a
release with the tag `vX.Y.Z`. Zenodo adds it to the same concept DOI.

## Optional: archive the official files

The Ministry of Health updates the official files, so the exact files used in the paper may
later be unavailable from dados.gov.br. They are under a CC BY licence, so you may deposit the
27 zip files (3.1 GB) as a separate Zenodo record (resource type Dataset). Credit the Ministry
of Health as the source, and link that record to this one. `data/raw/SHA256SUMS` identifies the
files.
