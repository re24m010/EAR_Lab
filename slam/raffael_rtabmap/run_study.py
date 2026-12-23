#!/usr/bin/env python3
"""Parameterstudie: jede Konfiguration n-mal ausfuehren (experiments/<sequenz>/<config>/run<k>/).
Vorhandene Laeufe werden uebersprungen.  python slam/raffael_rtabmap/run_study.py --configs noloop feat500 --repeats 3 --jobs 4"""
import argparse, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('--configs', nargs='+', required=True); ap.add_argument('--sequence', default='cafe1-1')
ap.add_argument('--repeats', type=int, default=3); ap.add_argument('--jobs', type=int, default=1)
a = ap.parse_args()

def job(x):
    cfg, k = x; out = ROOT / 'experiments' / a.sequence / cfg / f'run{k}'
    if (out / 'run_info_full.json').exists(): return f'{cfg} run{k}: vorhanden'
    r = subprocess.run([sys.executable, str(HERE / 'run_rtabmap.py'), '--out', str(out), '--config', cfg, '--sequence', a.sequence, '--no-cloud'], capture_output=True, text=True)
    return f'{cfg} run{k}: ' + ('ok' if r.returncode == 0 else 'FEHLER ' + r.stderr[-300:])

jobs = [(c, k) for k in range(1, a.repeats + 1) for c in a.configs]
with ThreadPoolExecutor(a.jobs) as ex:
    for m in ex.map(job, jobs): print(m, flush=True)
