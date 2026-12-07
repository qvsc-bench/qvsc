"""Check the bibliography of the preprint against Crossref and the arXiv API.

    python paper/scripts/check_refs.py fetch  > paper/generated/refs_metadata.json   # needs network
    python paper/scripts/check_refs.py compare paper/generated/refs_metadata.json      # offline

`fetch` downloads, for every entry of paper/refs.bib, the Crossref record of its DOI and the arXiv record
of its eprint. `compare` prints, entry by entry, title, first author, year, volume and first page as
written in refs.bib and as registered, and flags every difference.
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BIB = Path(__file__).resolve().parents[1] / "refs.bib"
UA = "qvsc-preprint-refcheck/1.0 (https://github.com/qvsc-bench/qvsc)"


def parse_bib(text: str) -> dict[str, dict]:
    out = {}
    for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", text, re.S):
        kind, key, body = m.group(1).lower(), m.group(2).strip(), m.group(3)
        fields = {"_type": kind}
        for f in re.finditer(r"(\w+)\s*=\s*\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}", body):
            fields[f.group(1).lower()] = f.group(2).strip()
        out[key] = fields
    return out


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as err:  # noqa: BLE001
            if attempt == 3:
                raise
            print(f"retry {url}: {err}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError


def fetch() -> dict:
    bib = parse_bib(BIB.read_text(encoding="utf-8"))
    res: dict[str, dict] = {}
    ids = {k: v["eprint"] for k, v in bib.items() if v.get("eprint")}
    if ids:
        q = urllib.parse.urlencode({"id_list": ",".join(ids.values()), "max_results": len(ids)})
        xml = get(f"https://export.arxiv.org/api/query?{q}")
        ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
        root = ET.fromstring(xml)
        by_id = {}
        for e in root.findall("a:entry", ns):
            aid = e.findtext("a:id", default="", namespaces=ns).rsplit("/", 1)[-1]
            aid = re.sub(r"v\d+$", "", aid)
            by_id[aid] = {
                "title": " ".join((e.findtext("a:title", default="", namespaces=ns)).split()),
                "authors": [a.findtext("a:name", default="", namespaces=ns) for a in e.findall("a:author", ns)],
                "published": e.findtext("a:published", default="", namespaces=ns),
                "journal_ref": e.findtext("arxiv:journal_ref", default="", namespaces=ns),
                "doi": e.findtext("arxiv:doi", default="", namespaces=ns),
            }
        for k, aid in ids.items():
            res.setdefault(k, {})["arxiv"] = by_id.get(aid, {"error": "not found"})
    for k, v in bib.items():
        doi = v.get("doi")
        if not doi:
            continue
        try:
            d = json.loads(get("https://api.crossref.org/works/" + urllib.parse.quote(doi)))["message"]
            res.setdefault(k, {})["crossref"] = {
                "title": " ".join((d.get("title") or [""])[0].split()),
                "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip() or a.get("name", "")
                            for a in d.get("author", [])],
                "container": (d.get("container-title") or [""])[0],
                "short": (d.get("short-container-title") or [""])[0],
                "volume": d.get("volume", ""), "page": d.get("page", "") or d.get("article-number", ""),
                "year": (d.get("issued", {}).get("date-parts") or [[None]])[0][0],
                "type": d.get("type", ""),
            }
        except Exception as err:  # noqa: BLE001
            res.setdefault(k, {})["crossref"] = {"error": str(err)}
        time.sleep(0.3)
    return res


def norm(s: str) -> str:
    s = re.sub(r"\\[a-zA-Z]+\s*|[{}$\\^_~'\"`]", "", s or "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def compare(meta_path: str) -> int:
    bib = parse_bib(BIB.read_text(encoding="utf-8"))
    meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    bad = 0
    for k, v in bib.items():
        m = meta.get(k, {})
        if not m:
            print(f"-- {k}: no DOI or eprint, not checked")
            continue
        for src in ("crossref", "arxiv"):
            r = m.get(src)
            if not r:
                continue
            if "error" in r:
                print(f"!! {k} [{src}]: {r['error']}")
                bad += 1
                continue
            issues = []
            if norm(v.get("title", "")) != norm(r["title"]):
                issues.append(f"title\n     bib: {v.get('title')}\n     reg: {r['title']}")
            first_bib = norm(v.get("author", "").split(" and ")[0].split(",")[0])
            first_reg = norm(r["authors"][0].split()[-1]) if r["authors"] else ""
            if first_reg and first_bib and first_bib.split()[-1] != first_reg.split()[-1]:
                issues.append(f"first author: bib {first_bib!r} vs reg {r['authors'][0]!r}")
            if src == "crossref":
                if v.get("year") and r["year"] and str(r["year"]) != v["year"]:
                    issues.append(f"year: bib {v['year']} vs reg {r['year']}")
                if v.get("volume") and r["volume"] and r["volume"] != v["volume"]:
                    issues.append(f"volume: bib {v['volume']} vs reg {r['volume']}")
                if v.get("pages") and r["page"] and r["page"].split("-")[0] != v["pages"]:
                    issues.append(f"pages: bib {v['pages']} vs reg {r['page']}")
                n_bib = 0 if "others" in v.get("author", "") else len(v.get("author", "").split(" and "))
                if n_bib and len(r["authors"]) and n_bib != len(r["authors"]):
                    issues.append(f"authors: bib {n_bib} vs reg {len(r['authors'])}")
            else:
                if v.get("year") and r.get("published", "")[:4] != v["year"] and v["_type"] == "misc":
                    issues.append(f"year: bib {v['year']} vs arXiv {r.get('published', '')[:10]}")
                if r.get("journal_ref") or r.get("doi"):
                    issues.append(f"(info) arXiv journal_ref: {r.get('journal_ref')} doi: {r.get('doi')}")
            tag = "ok" if not [i for i in issues if not i.startswith("(info)")] else "!!"
            bad += tag == "!!"
            print(f"{tag} {k} [{src}] {r['title'][:90]}")
            for i in issues:
                print("   ", i)
            if src == "arxiv" or "others" in v.get("author", ""):
                print("    authors:", ", ".join(r["authors"][:12]) + (" ..." if len(r["authors"]) > 12 else ""))
            if src == "crossref":
                print(f"    {r['container']} ({r['short']}) {r['volume']}, {r['page']} ({r['year']})")
    print(f"\n{bad} entries with differences")
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["fetch"]:
        json.dump(fetch(), sys.stdout, indent=1, ensure_ascii=False)
    elif sys.argv[1:2] == ["compare"]:
        sys.exit(compare(sys.argv[2]))
    else:
        print(__doc__)
