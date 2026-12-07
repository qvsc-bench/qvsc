# QvsC preprint

Source of the preprint *QvsC: an open, verifiable benchmark of quantum and classical optimization on
the same instances* (R. Marino), describing release 0.2.0 of this repository.

No number in the text is typed by hand. Every number, the rows of Table II and the three figures are
generated from the repository data (`docs/data/*.json` and the submission folders) by two scripts:

| Script | Writes |
|:--|:--|
| [`scripts/make_numbers.py`](scripts/make_numbers.py) | `generated/numbers.tex` (one `\newcommand` per number) and `generated/tab_cross_rows.tex` (rows of Table II) |
| [`scripts/make_figures.py`](scripts/make_figures.py) | `generated/fig_mis_rydberg.pdf`, `generated/fig_labs_scaling.pdf`, `generated/fig_marketsplit.pdf` |
| [`scripts/check_refs.py`](scripts/check_refs.py) | compares `refs.bib` with Crossref and arXiv (run by the workflow `preprint-refs.yml`, because the APIs may be unreachable locally) |
| [`scripts/make_arxiv.sh`](scripts/make_arxiv.sh) | runs the two generators, compiles, and packs `qvsc-arxiv.tar.gz` for arXiv |

## Build

From the repository root, with the package installed (`pip install -e .`) and a TeX Live with
`revtex4-2`:

```bash
python paper/scripts/make_numbers.py
python paper/scripts/make_figures.py
cd paper && latexmk -pdf main.tex
```

`bash paper/scripts/make_arxiv.sh` does the same and also writes the arXiv archive (arXiv does not run
BibTeX, so the archive contains `main.bbl`).

If the leaderboard data change, rerun the two scripts: the text follows. Statements in words (for
example "no quantum or hybrid row reaches a target that the classical references miss") are checked by
`make_numbers.py` and exposed as numbers (`\MISqhBeatsBR`), so a change in the data shows up in the PDF.

## Bibliography check

Push to the branch `preprint-refs` (or run the workflow by hand) to fetch the Crossref and arXiv record of
every entry with a DOI or an arXiv id. The result is committed to the branch `preprint-refs-results`
(`paper/generated/refs_check.txt`). The remaining differences at the time of writing are accents,
Unicode characters in titles, the online-first year of two journal articles, and an arXiv title that
differs from the published one.
