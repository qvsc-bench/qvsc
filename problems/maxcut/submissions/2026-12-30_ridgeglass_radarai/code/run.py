"""Reproduce RidgeGlass. Run in a checkout of qvsc at the revision in README.md."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import monotonic

CODE = Path(__file__).resolve().parent
BUDGET = 900
MARGIN = 2.0
SEEDS = list(range(1, 11))
SOURCE = ['packed.hpp', 'merge.hpp', 'ridge.cpp', 'check.cpp', 'run.py']
CMD = ['clang++', '-std=c++17', '-O3', '-mcpu=native', '-ffp-contract=off']


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def save(path, record):
    with path.open('x') as f:
        json.dump(record, f, indent=1, sort_keys=True)
        f.write('\n')


def settings():
    from qvsc.maxcut.registry import INDEX, load_index, target
    group = []
    for name, row in load_index().items():
        if 'hardware-native' not in row['tracks']:
            continue
        assert (row['family'] in ('heavyhex', 'pegasus', 'zephyr') or
                row['family'] == 'planted' and name.startswith('planted-loops-'))
        assert row['license'] == 'CC-BY-4.0 (QvsC)'
        group.append(dict(name=name, family=row['family'], n=row['n'], m=row['m'],
                          target=target(row), sha256=row['sha256']))
    assert len(group) == 51
    return dict(method='RidgeGlass v1', inputs=sorted(group, key=lambda r: (-r['m'], r['name'])),
                index_sha256=sha(INDEX), seeds=SEEDS, budget=BUDGET, margin=MARGIN,
                source={f: sha(CODE/f) for f in SOURCE}, flags=CMD)


def build(work):
    work.mkdir()
    cfg = settings()
    save(work/'plan.json', dict(cfg, created=utc()))
    version = subprocess.check_output([CMD[0], '--version'], text=True).strip()
    env = dict(os.environ, TMPDIR=str(work), CLANG_MODULE_CACHE_PATH=str(work/'clangcache'))
    start = monotonic()
    subprocess.run(CMD + ['ridge.cpp', '-o', str(work/'ridge')], cwd=CODE, env=env, check=True)
    elapsed = monotonic() - start
    record = dict(compiler=version, operating_system=platform.platform(), python=platform.python_version(),
                  seconds=elapsed, binary=sha(work/'ridge'), plan=sha(work/'plan.json'), created=utc())
    save(work/'build.json', record)
    print(record, flush=True)


def payload(graph):
    return (f'{graph.n} {graph.m}\n' +
            ''.join(f'{u+1} {v+1} {w}\n' for u, v, w in graph.edges)).encode('ascii')


def stream(log, graph):
    from qvsc.maxcut.verify import verify
    lines = log.read_text().splitlines()
    status, elapsed, cycles = lines.pop().split()
    assert status == 'done'
    history = []
    for line in lines:
        when, score, bits = line.split()
        when, score = float(when), int(score)
        assert len(bits) == graph.n and set(bits) <= {'0', '1'}
        assert not history or (history[-1][0] <= when and history[-1][1] < score)
        side = [i+1 for i, b in enumerate(bits) if b == '1']
        verdict = verify(graph, side)
        assert verdict.valid and verdict.cut == score
        history.append([when, score])
    assert history[0] == [0., 0] and history[-1][0] <= float(elapsed)
    return history, float(elapsed), int(cycles), bits


def run(work, segment):
    from qvsc.maxcut.graph import graph_hash, read_maxcut
    from qvsc.maxcut.registry import instance_path
    cfg = settings()
    plan = json.loads((work/'plan.json').read_text())
    plan.pop('created')
    assert plan == cfg
    build = json.loads((work/'build.json').read_text())
    assert build['plan'] == sha(work/'plan.json') and build['binary'] == sha(work/'ridge')
    charge = build['seconds']
    end = monotonic() + segment
    for seed in cfg['seeds']:
        for row in cfg['inputs']:
            name = row['name']
            dest = work / f'{name}--{seed}.json'
            if dest.exists():
                assert json.loads(dest.read_text())['state'] in ('hit', 'miss')
                continue
            if monotonic() >= end:
                return
            save(dest.with_suffix('.start'), dict(seed=seed, instance=name, utc=utc(),
                                                 binary=build['binary'], plan=build['plan']))
            start = monotonic()
            try:
                graph = read_maxcut(instance_path(row))
                assert graph.n == row['n'] and graph.m == row['m'] and graph_hash(graph) == row['sha256']
                data = payload(graph)
                remaining = BUDGET - MARGIN - charge - (monotonic() - start)
                assert remaining > 0
                cmd = [work/'ridge', str(seed), str(row['target']), str(remaining)]
                log = dest.with_suffix('.log')
                with log.open('xb') as out, dest.with_suffix('.err').open('xb') as err:
                    subprocess.run(cmd, input=data, stdout=out, stderr=err, check=True)
                trace, elapsed, cycles, bits = stream(log, graph)
                best = trace[-1][1]
                assert all(score < row['target'] for _, score in trace[:-1])
                total = charge + (monotonic() - start)
                assert elapsed <= total <= BUDGET
                # Conservatively charge process creation, full build, I/O and
                # verification of every improvement to all trajectory entries.
                trajectory = [[total - elapsed + t, score] for t, score in trace]
                state = 'hit' if best >= row['target'] else 'miss'
                result = dict(seed=seed, instance=name, target=row['target'], score=best,
                              state=state, bits=bits, cycles=cycles, log_sha256=sha(log),
                              trajectory=trajectory, time_to_best_s=trajectory[-1][0],
                              total_time_s=total, child_time_s=elapsed, search_limit_s=remaining)
            except BaseException as exc:
                save(dest, dict(seed=seed, instance=name, state='error', error=repr(exc),
                                total_time_s=charge+monotonic()-start, completed=utc()))
                raise
            save(dest, dict(result, completed=utc()))
            print(utc(), seed, name, best, '/', row['target'], state, cycles, round(total, 3), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action', choices=('build', 'run'))
    ap.add_argument('output', type=Path)
    ap.add_argument('--root', type=Path, default=Path.cwd())
    ap.add_argument('--seconds', type=int, default=10**9,
                    help='stop starting new runs when the segment expires, leaving the current run intact')
    args = ap.parse_args()
    if not __debug__:
        raise SystemExit('use Python without -O')
    sys.path.insert(0, str(args.root.resolve()))
    if args.action == 'build':
        build(args.output.resolve())
    else:
        run(args.output.resolve(), args.seconds)
