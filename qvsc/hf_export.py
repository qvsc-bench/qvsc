"""Build (and optionally upload) the Hugging Face copy of the QvsC dataset.

    python -m qvsc.hf_export --out build/hf                  # build the folder, no network
    python -m qvsc.hf_export --out build/hf --push           # build, then upload to qvsc-bench/qvsc
    python -m qvsc.hf_export --out build/hf --push --repo someone/qvsc-test

GitHub (github.com/qvsc-bench/qvsc) is the source of truth. The Hugging Face dataset
(huggingface.co/datasets/qvsc-bench/qvsc) is a read-only copy, rebuilt from this repository by
.github/workflows/hf-sync.yml after every change on `main` that passes validation. Nothing is
generated here: files are copied as they are in the repository, plus one `results.csv` per problem
that concatenates the submissions' `results.csv` files so that the Hub viewer can show them.

What is copied, problem by problem (see hf/README.md for the dataset card):

    mis, maxcut   instances/ (graphs, index.csv, SOURCES.md and, for Max-Cut, references.csv,
                  planted.csv and topologies/), submissions/ (results and solution files)
    labs          instances/ (index, reference sequences, SOURCES.md), reference/, submissions/.
                  An instance is a length N: there are no instance files.
    marketsplit   instances/ (QOBLIB and hidden instances, index.csv, hidden.csv, SOURCES.md), reference/
                  (QOBLIB submissions), submissions/
    ksat          instances/ (index.csv.gz and SOURCES.md only: QvsC does not redistribute the CNF
                  files, which stay with their publishers), reference/ (per-instance results of
                  RandCSPBench and Pelofske et al.), submissions/

and the leaderboard data of the web page (docs/data/*.json) under leaderboard/.

Safety checks before anything is written or uploaded:

* only files tracked under the folders above are copied; the maintainers' planted-instance secret
  lives outside the repository and is never read;
* no exported file may have the SHA-256 of a planted solution listed in
  problems/maxcut/instances/planted.csv or problems/marketsplit/instances/hidden.csv (that would
  publish a hidden solution), and no file name may
  mention a seed or a secret;
* every instance listed in an index must be present (K-SAT excepted, which ships no instances).

Only --push needs a third-party package (huggingface_hub) and the HF_TOKEN environment variable.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import shutil
import string
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROBLEMS = ROOT / "problems"
HF_DIR = ROOT / "hf"
DEFAULT_REPO = "qvsc-bench/qvsc"

# (problem, folders copied from problems/<problem>/, files kept from instances/ when not all)
LAYOUT = {
    "mis": ["instances", "reference", "submissions"],
    "maxcut": ["instances", "submissions"],
    "labs": ["instances", "reference", "submissions"],
    "ksat": ["instances", "reference", "submissions"],
    "marketsplit": ["instances", "reference", "submissions"],
}
KSAT_INSTANCE_FILES = {"index.csv.gz", "SOURCES.md"}
SKIP_NAMES = {"__pycache__", ".DS_Store"}
FORBIDDEN_NAME = re.compile(r"secret|seed|private", re.IGNORECASE)
INSTANCE_EXT = {"mis": ".gph.gz", "maxcut": ".mc.gz", "marketsplit": ".dat.gz"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def planted_hashes() -> set[str]:
    out = set()
    for path in (PROBLEMS / "maxcut" / "instances" / "planted.csv", PROBLEMS / "marketsplit" / "instances" / "hidden.csv"):
        if path.exists():
            # a hidden solution found by a published submission without the secret (column found_by of
            # marketsplit/instances/hidden.csv) is a published result, no longer secret
            out |= {r["solution_sha256"].lower() for r in read_csv(path) if not r.get("found_by")}
    return out


def not_redistributed() -> set[str]:
    """File names of the indexed instances QvsC must not copy (problems/mis/instances/*/FETCH.csv)."""
    out = set()
    for f in (PROBLEMS / "mis" / "instances").glob("*/FETCH.csv"):
        out |= {r["name"] + ".gph.gz" for r in read_csv(f)}
    return out


def copy_tree(src: Path, dst: Path, keep=None) -> list[Path]:
    """Copy src to dst; `keep`, if given, filters the top-level entries of src by name."""
    out = []
    skip = not_redistributed()
    for path in sorted(src.rglob("*")):
        rel = path.relative_to(src)
        if any(part in SKIP_NAMES for part in rel.parts) or path.suffix == ".pyc" or path.name in skip:
            continue
        if keep is not None and rel.parts[0] not in keep:
            continue
        if path.is_dir():
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        out.append(target)
    return out


def merge_results(problem: str, out: Path) -> int:
    """Concatenate the submissions' results.csv into <problem>/results.csv, one row per result."""
    rows, fields = [], ["submission", "method", "paradigm", "platform", "date"]
    for sub in sorted((PROBLEMS / problem / "submissions").iterdir()):
        res = sub / "results.csv"
        if not res.exists():
            continue
        meta = {}
        toml = sub / "submission.toml"
        if toml.exists():
            meta = tomllib.loads(toml.read_text(encoding="utf-8")).get("submission", {})
        for r in read_csv(res):
            for k in r:
                if k not in fields:
                    fields.append(k)
            rows.append({"submission": sub.name, "method": meta.get("method", ""),
                         "paradigm": meta.get("paradigm", ""),
                         "platform": (meta.get("quantum") or {}).get("platform", ""),   # hardware | simulator
                         "date": str(meta.get("date", "")), **r})
    with open(out / problem / "results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def check_instances(problem: str, out: Path) -> int:
    """Every instance of the index must have its file; returns the number of instances."""
    if problem == "ksat":
        return len(read_csv(out / "ksat" / "instances" / "index.csv.gz"))
    rows = read_csv(out / problem / "instances" / "index.csv")
    if problem in INSTANCE_EXT:
        # instances whose source has no licence are indexed but not redistributed (python -m qvsc.mis.fetch)
        missing = [r["name"] for r in rows if not r.get("license", "").startswith("no licence")
                   if not (out / problem / "instances" / r["family"] / f"{r['name']}{INSTANCE_EXT[problem]}").exists()]
        if missing:
            raise SystemExit(f"{problem}: {len(missing)} indexed instances have no file, e.g. {missing[:3]}")
    return len(rows)


def safety_check(files: list[Path], out: Path) -> None:
    hidden = planted_hashes()
    for f in files:
        rel = f.relative_to(out).as_posix()
        if FORBIDDEN_NAME.search(f.name):
            raise SystemExit(f"refusing to export {rel}: its name mentions a seed, a secret or private data")
        if hidden and sha256(f) in hidden:
            raise SystemExit(f"refusing to export {rel}: it is a hidden planted solution (hash in planted.csv)")


def source_commit() -> str:
    """The GitHub commit the copy is built from (GITHUB_SHA in Actions, else the local HEAD)."""
    sha = os.environ.get("GITHUB_SHA", "")
    if not sha:
        try:
            sha = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True,
                                 text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            sha = "unknown"
    return sha[:12]


def render_card(stats: dict) -> str:
    template = string.Template((HF_DIR / "README.md").read_text(encoding="utf-8"))
    return template.substitute({k: f"{v:,}" if isinstance(v, int) else v for k, v in stats.items()})


def build(out: Path) -> dict:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    files: list[Path] = []
    stats: dict = {}
    for problem, folders in LAYOUT.items():
        for folder in folders:
            src = PROBLEMS / problem / folder
            if not src.exists():
                continue
            if problem == "ksat" and folder == "instances":
                keep = KSAT_INSTANCE_FILES
            else:
                keep = None
            files += copy_tree(src, out / problem / folder, keep)
        stats[f"{problem}_instances"] = check_instances(problem, out)
        stats[f"{problem}_results"] = merge_results(problem, out)
        stats[f"{problem}_submissions"] = sum(1 for p in (PROBLEMS / problem / "submissions").iterdir() if p.is_dir())
        files.append(out / problem / "results.csv")
    files += copy_tree(ROOT / "docs" / "data", out / "leaderboard")
    for name in ("LICENSE", "CITATION.cff"):
        shutil.copy2(ROOT / name, out / name)
        files.append(out / name)
    shutil.copy2(HF_DIR / "LICENSES.md", out / "LICENSES.md")
    files.append(out / "LICENSES.md")
    stats["commit"] = source_commit()
    stats["size_mb"] = round(sum(f.stat().st_size for f in files) / 1e6)
    (out / "README.md").write_text(render_card(stats), encoding="utf-8")
    files.append(out / "README.md")
    safety_check(files, out)
    stats["files"] = len(files)
    stats["bytes"] = sum(f.stat().st_size for f in files)
    return stats


def push(out: Path, repo: str, message: str) -> None:
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise SystemExit("HF_TOKEN is not set: nothing uploaded")
    from huggingface_hub import HfApi  # only needed here

    api = HfApi(token=token)
    if not api.repo_exists(repo, repo_type="dataset"):
        api.create_repo(repo, repo_type="dataset", private=False)
    # delete_patterns="*" makes the Hub copy an exact mirror: files removed from GitHub are removed
    # there too (.gitattributes is always kept by huggingface_hub). An upload with no changes makes no commit.
    api.upload_folder(folder_path=out, repo_id=repo, repo_type="dataset", commit_message=message,
                      delete_patterns="*")
    print(f"uploaded to https://huggingface.co/datasets/{repo}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT / "build" / "hf")
    ap.add_argument("--push", action="store_true", help="upload the folder (needs HF_TOKEN)")
    ap.add_argument("--repo", default=DEFAULT_REPO, help=f"Hub dataset id (default {DEFAULT_REPO})")
    ap.add_argument("--message", default="Sync from GitHub", help="commit message on the Hub")
    args = ap.parse_args(argv)
    stats = build(args.out)
    print(json.dumps(stats, indent=1))
    if args.push:
        push(args.out, args.repo, args.message)


if __name__ == "__main__":
    main()
