"""Command-line interface: ``python -m sisagua_ecoli <command>``.

Commands, in the order of a full reproduction from the official files:

    download   download the official zip files from the Ministry of Health (about 3.1 GB)
    verify     compare the official files and the extracts with the published checksums
    extract    rebuild the extracts in data/extracts/ from the official files (about ten minutes)
    analyse    compute every number, table and figure of the paper from the extracts (about a minute)

The extracts are included in this release, so ``analyse`` alone reproduces the paper.
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

from . import __version__, sources
from .config import DEFAULT_EXTRACT_DIR, DEFAULT_OUTPUT_DIR, DEFAULT_RAW_DIR

log = logging.getLogger("sisagua_ecoli")


def _download(args: argparse.Namespace) -> int:
    for official in sources.official_files():
        sources.download(official, args.raw)
    log.info("Files downloaded later than 3 December 2026 may differ from those used in the paper; "
             "run 'python -m sisagua_ecoli verify' to see which.")
    return 0


def _verify(args: argparse.Namespace) -> int:
    from .extract import content_sha256

    problems = 0
    expected = sources.read_checksums(DEFAULT_RAW_DIR / "SHA256SUMS")
    log.info("Official files in %s:", args.raw)
    for official in sources.official_files():
        local = sources.find_raw(args.raw, official)
        if local is None:
            log.info("  missing    %s", official.name)
            continue
        same = sources.sha256(local) == expected[official.name]
        problems += not same
        log.info("  %s %s", "ok        " if same else "DIFFERENT ", local.name)

    expected = sources.read_checksums(DEFAULT_EXTRACT_DIR / "SHA256SUMS")
    log.info("Extracts in %s:", args.extracts)
    for name, checksum in expected.items():
        path = args.extracts / name
        if not path.exists():
            log.info("  missing    %s", name)
            problems += 1
            continue
        same = content_sha256(path) == checksum
        problems += not same
        log.info("  %s %s", "ok        " if same else "DIFFERENT ", name)
    log.info("All present files match." if problems == 0 else f"{problems} file(s) differ or are missing.")
    return 0 if problems == 0 else 1


def _extract(args: argparse.Namespace) -> int:
    from .extract import build

    build(args.raw, args.extracts)
    return 0


def _analyse(args: argparse.Namespace) -> int:
    if not args.no_figures and shutil.which("latex") is None:
        log.error("The figures are typeset with LaTeX, which was not found. Install a LaTeX "
                  "distribution (TeX Live, MiKTeX or MacTeX) or run with --no-figures; every number "
                  "and table is still computed.")
        return 2
    from .analysis import run

    run(args.extracts, args.out, with_figures=not args.no_figures)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sisagua_ecoli",
        description="Reproduce the analysis of E. coli in Sabesp's drinking-water monitoring "
                    "(SISAGUA, Brazil).",
        epilog="The extracts are included, so 'analyse' alone reproduces every number of the paper.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(title="commands", required=True, metavar="COMMAND")

    raw = {"type": Path, "default": DEFAULT_RAW_DIR, "help": "folder of the official zip files (default: data/raw)"}
    extracts = {"type": Path, "default": DEFAULT_EXTRACT_DIR, "help": "folder of the extracts (default: data/extracts)"}

    p = commands.add_parser("analyse", aliases=["analyze"],
                            help="compute every number, table and figure of the paper (about a minute)")
    p.add_argument("--extracts", **extracts)
    p.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_DIR,
                   help="folder for numbers.tex, tables/, figures/ and results/ (default: outputs)")
    p.add_argument("--no-figures", action="store_true", help="skip the figures (they need LaTeX)")
    p.set_defaults(func=_analyse)

    p = commands.add_parser("extract", help="rebuild the extracts from the official files (about ten minutes)")
    p.add_argument("--raw", **raw)
    p.add_argument("--extracts", **extracts)
    p.set_defaults(func=_extract)

    p = commands.add_parser("verify", help="compare the official files and the extracts with the published checksums")
    p.add_argument("--raw", **raw)
    p.add_argument("--extracts", **extracts)
    p.set_defaults(func=_verify)

    p = commands.add_parser("download", help="download the official files (about 3.1 GB)")
    p.add_argument("--raw", **raw)
    p.set_defaults(func=_download)
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
