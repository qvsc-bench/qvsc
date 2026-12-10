"""Record the machine and software a run was made on: one environment.json per job.

Every QvsC run from Phase B on writes this file next to its results, so that a time in a leaderboard
can be traced to the processor, memory, operating system, compiler, Python packages, repository
commit and container image that produced it. results.csv keeps its `cpu` column (the processor model,
what the tables show); environment.json holds the rest.

    python -m qvsc.env                      # print the JSON
    python -m qvsc.env --out environment.json --job mis-arw-03

Only the standard library is used, and every probe is optional: a field that cannot be read on a
machine is null, never a guess. Fields:

    schema              version of this layout (1)
    recorded_at         UTC time of the snapshot (ISO 8601)
    job                 the label given with --job (for example the workflow job name), or null
    cpu                 model, vendor, logical_cpus, physical_cores (cores per socket x sockets, as the
                        machine reports them: on a virtual machine, its virtual topology), sockets, threads_per_core,
                        mhz_max, cache (L1d/L1i/L2/L3 as lscpu prints them), flags_avx (AVX-family
                        flags), hypervisor
    memory_gb           total RAM, in GiB
    os                  kernel, distribution (PRETTY_NAME of /etc/os-release), libc
    toolchain           gcc, cmake, python; compilers: the lines of build/compilers.txt
                        (scripts/build_all.sh: which flags built which binary)
    python_packages     name -> version of the installed distributions that QvsC's runs use
    repository          commit, dirty (uncommitted changes in tracked files)
    container           inside the QvsC image: its description (/opt/qvsc/image.txt) and the image
                        reference passed in the variable QVSC_IMAGE (null if the caller did not set it;
                        a run that should name the image by digest sets it to name@sha256:...);
                        outside the image: null
    github_actions      run_id, run_attempt, workflow, job, runner_name, runner_os, runner_arch,
                        when the variables are set; otherwise null
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

SCHEMA = 1
ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ["ortools", "numpy", "pandas", "matplotlib", "nbconvert", "ipykernel"]
IMAGE_TXT = Path("/opt/qvsc/image.txt")


def _run(cmd: list[str], cwd: Path | None = None) -> str | None:
    if shutil.which(cmd[0]) is None:
        return None
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20, cwd=cwd,
                             env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() if out.returncode == 0 else None


def parse_lscpu(text: str) -> dict:
    """The fields of `lscpu` output that describe the processor (key: value lines)."""
    kv = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip()

    def num(key, conv=int):
        v = kv.get(key)
        if v is None:
            return None
        m = re.match(r"[\d.]+", v)
        return conv(m.group()) if m else None

    cores = num("Core(s) per socket")
    sockets = num("Socket(s)")
    flags = kv.get("Flags", "").split()
    return {
        "model": kv.get("Model name"),
        "vendor": kv.get("Vendor ID"),
        "logical_cpus": num("CPU(s)"),
        "physical_cores": cores * sockets if cores and sockets else None,
        "sockets": sockets,
        "threads_per_core": num("Thread(s) per core"),
        "mhz_max": num("CPU max MHz", float),
        "cache": {k: kv[n] for k, n in (("L1d", "L1d cache"), ("L1i", "L1i cache"),
                                         ("L2", "L2 cache"), ("L3", "L3 cache")) if n in kv} or None,
        "flags_avx": sorted(f for f in flags if f.startswith("avx")) or None,
        "hypervisor": kv.get("Hypervisor vendor"),
    }


def cpu_info() -> dict:
    text = _run(["lscpu"])
    info = parse_lscpu(text) if text else {}
    if not info.get("model"):                    # no lscpu: /proc/cpuinfo, as the run scripts do
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    info["model"] = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass
        info.setdefault("model", platform.processor() or None)
    if not info.get("logical_cpus"):
        info["logical_cpus"] = os.cpu_count()
    return info


def memory_gb() -> float | None:
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 1024 ** 2, 1)
    except OSError:
        pass
    return None


def os_info() -> dict:
    distro = None
    try:
        for line in open("/etc/os-release"):
            if line.startswith("PRETTY_NAME="):
                distro = line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    libc = " ".join(platform.libc_ver()).strip() or None
    return {"kernel": platform.release() or None, "distribution": distro, "libc": libc}


def toolchain() -> dict:
    gcc = _run(["gcc", "-dumpfullversion"])
    cmake = _run(["cmake", "--version"])
    log = ROOT / "build" / "compilers.txt"
    return {
        "gcc": gcc,
        "cmake": cmake.splitlines()[0].split()[-1] if cmake else None,
        "python": platform.python_version(),
        "compilers": log.read_text().splitlines() if log.exists() else None,
    }


def python_packages() -> dict:
    out = {}
    for name in PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            pass
    return out


def repository() -> dict:
    commit = _run(["git", "rev-parse", "HEAD"], cwd=ROOT)
    status = _run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT)
    return {"commit": commit, "dirty": bool(status) if status is not None else None}


def container() -> dict | None:
    if not IMAGE_TXT.exists():
        return None
    desc = {}
    for line in IMAGE_TXT.read_text().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            desc[k.strip()] = v.strip()
    return {"image": os.environ.get("QVSC_IMAGE"), "description": desc}


def github_actions() -> dict | None:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return None
    keys = {"run_id": "GITHUB_RUN_ID", "run_attempt": "GITHUB_RUN_ATTEMPT", "workflow": "GITHUB_WORKFLOW",
            "job": "GITHUB_JOB", "runner_name": "RUNNER_NAME", "runner_os": "RUNNER_OS",
            "runner_arch": "RUNNER_ARCH"}
    return {k: os.environ.get(v) for k, v in keys.items()}


def snapshot(job: str | None = None) -> dict:
    """Everything above, as one JSON-ready dict."""
    return {
        "schema": SCHEMA,
        "recorded_at": _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat(),
        "job": job,
        "cpu": cpu_info(),
        "memory_gb": memory_gb(),
        "os": os_info(),
        "toolchain": toolchain(),
        "python_packages": python_packages(),
        "repository": repository(),
        "container": container(),
        "github_actions": github_actions(),
    }


REQUIRED = ["schema", "recorded_at", "cpu", "memory_gb", "os", "toolchain", "repository"]


def check(data) -> list[str]:
    """Errors of an environment.json read back from a submission (the validators call this). Checks that
    the required fields are present and that cpu.model is not empty; it does not check the other values."""
    if not isinstance(data, dict):
        return ["environment.json: not a JSON object"]
    err = [f"environment.json: missing field '{k}'" for k in REQUIRED if k not in data]
    if "schema" in data and data["schema"] != SCHEMA:
        err.append(f"environment.json: unknown schema {data['schema']!r} (expected {SCHEMA})")
    cpu = data.get("cpu")
    if not isinstance(cpu, dict) or not cpu.get("model"):
        err.append("environment.json: cpu.model is empty")
    return err


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, help="write the JSON here (default: print it)")
    ap.add_argument("--job", help="label of the job, e.g. the workflow job name")
    a = ap.parse_args(argv)
    text = json.dumps(snapshot(a.job), indent=2, sort_keys=False) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text)
        print(f"wrote {a.out}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
