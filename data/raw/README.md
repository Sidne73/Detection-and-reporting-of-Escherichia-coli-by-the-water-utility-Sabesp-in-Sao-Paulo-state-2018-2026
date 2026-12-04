# Official files

Put the 27 official SISAGUA zip files here (3.1 GB), or let the code fetch them:

    python -m sisagua_ecoli download

Then check that they are the files used in the paper:

    python -m sisagua_ecoli verify

`SHA256SUMS` holds their checksums, in the format of the `sha256sum` tool. A browser may save
a second download of a file as `name(1).zip` or `name (1).zip`; the code recognises those names
too. The files are needed only to rebuild the extracts in `../extracts/`
(`python -m sisagua_ecoli extract`); the analysis itself runs from the extracts. See
`../README.md` for the sources and the licence.
