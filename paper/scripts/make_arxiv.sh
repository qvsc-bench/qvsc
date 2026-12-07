#!/usr/bin/env bash
# Build the preprint and pack the files arXiv needs (arXiv does not run BibTeX, so main.bbl is included).
# Run from the repository root: bash paper/scripts/make_arxiv.sh
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/make_numbers.py
python scripts/make_figures.py
latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
tar -czf qvsc-arxiv.tar.gz main.tex main.bbl generated/numbers.tex generated/tab_cross_rows.tex generated/fig_*.pdf
echo "wrote paper/qvsc-arxiv.tar.gz and paper/main.pdf"
