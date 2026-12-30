"""Build and benchmark MirrorTabu on every odd open length. No network or publishing."""
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import monotonic

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / 'official/problems/labs/instances/index.csv'
WORK = ROOT / 'run'
SEARCH = WORK / 'mirror'
NAMES = list(range(67, 128, 2))
SEEDS = list(range(1, 11))
BUDGET = 90
TIMER_MARGIN = 0.5


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def write(file, obj):
    with file.open('x') as out:
        json.dump(obj, out, indent=2, sort_keys=True)
        out.write('\n')


def plan():
    rows = {r['name']:r for r in csv.DictReader(DATA.open())}
    limits = {}
    for n in NAMES:
        full, skew = rows[f'labs-{n}'], rows[f'labs-skew-{n}']
        target = int(full['best_known'])
        # Stop at the proven subspace optimum if the open target is unreachable in this domain.
        floor = int(skew['best_known']) if skew['status']=='optimal' else target
        assert target <= floor
        limits[str(n)] = {'target': target, 'stop_energy': floor}
    return dict(method='MirrorTabu v1', lengths=NAMES, seeds=SEEDS, seconds=BUDGET,
                limits=limits, source=sha(HERE/'mirror.cpp'), runner=sha(HERE/'run.py'),
                input_sha256=sha(DATA), margin_s=TIMER_MARGIN)


def build():
    WORK.mkdir()
    cfg=plan()
    write(WORK/'plan.json',dict(cfg,created=utc()))
    version=subprocess.check_output(['clang++','--version'],text=True).strip()
    cmd=['clang++','-std=c++17','-O3','-mcpu=native','mirror.cpp','-o',str(SEARCH)]
    env=dict(os.environ, TMPDIR=str(WORK), CLANG_MODULE_CACHE_PATH=str(WORK/'clangcache'))
    start=monotonic()
    subprocess.run(cmd,cwd=HERE,env=env,check=True)
    elapsed=monotonic()-start
    checked=subprocess.check_output([SEARCH,'--test'],text=True).strip()
    write(WORK/'build.json',dict(compiler=version,command=cmd,platform=platform.platform(),
          elapsed_s=elapsed,sha256=sha(SEARCH),tested=checked,created=utc()))
    print(checked,'build',elapsed,flush=True)


def energy(bits):
    assert set(bits) <= set('+-')
    s=[1 if c=='+' else -1 for c in bits]
    mid=len(s)//2
    assert all(s[mid+k]==(-1)**k*s[mid-k] for k in range(1,mid+1))
    return sum(sum(a*b for a,b in zip(s,s[k:]))**2 for k in range(1,len(s)))


def benchmark(segment_seconds):
    # A segment is foreground work. Resuming skips only runs with intact raw results.
    cfg=json.loads((WORK/'plan.json').read_bytes())
    cfg.pop('created')
    assert cfg==plan()
    build_info=json.loads((WORK/'build.json').read_bytes())
    assert sha(SEARCH)==build_info['sha256']
    # Count the full measured compile time in every run, including on resume.
    charge=build_info['elapsed_s']
    search_time=BUDGET-charge-TIMER_MARGIN
    assert search_time>1
    seg_start=monotonic()
    for seed in SEEDS:
        for n in NAMES:
            dest=WORK/f'{n}-{seed}.json'
            if dest.is_file():
                old=json.loads(dest.read_bytes())
                assert old['seed']==seed and old['n']==n
                continue
            if monotonic()-seg_start>=segment_seconds:
                return
            spec=cfg['limits'][str(n)]
            cmd=[str(SEARCH),str(n),str(spec['stop_energy']),str(seed),str(search_time)]
            write(WORK/f'{n}-{seed}.start',dict(n=n,seed=seed,start=utc(),command=cmd))
            t=monotonic()
            proc=subprocess.run(cmd,capture_output=True,text=True)
            if proc.returncode:
                write(dest, dict(n=n,seed=seed,failure=proc.returncode,stderr=proc.stderr,**spec,
                                 total_time_s=charge+monotonic()-t,completed=utc()))
                raise RuntimeError('solver failed, preserved in '+dest.name)
            size,rng,e,evals,elapsed,steps,episodes,child_time,signs=proc.stdout.split()
            assert int(size)==n==len(signs) and int(rng)==seed and energy(signs)==int(e)
            elapsed_wall=monotonic()-t
            # Include launch and validation in total time. First-hit time charges all
            # external overhead too, a conservative bound on the solver's first hit.
            total=charge+elapsed_wall
            time_best=total-float(child_time)+float(elapsed)
            hit=int(e)<=spec['target']
            obj=dict(n=n,seed=seed,sequence=signs,energy=int(e),reached=int(hit),**spec,
                     time_to_target_s=time_best if hit else None,
                     evals_to_target=int(steps) if hit else None,total_time_s=total,
                     total_evals=int(evals),episodes=int(episodes),elapsed_child_s=float(child_time),
                     completed=utc(),stdout=proc.stdout.strip())
            write(dest,obj)
            print(n,seed,e,'/',spec['target'],'hit' if hit else 'miss',
                  round(elapsed_wall,3),'s',evals,'eval',flush=True)


if __name__=='__main__':
    if sys.argv[1]=='build':
        build()
    elif sys.argv[1]=='run':
        benchmark(int(sys.argv[2]))
    else:
        raise SystemExit('run.py build | run.py run SEGMENT_SECONDS')
