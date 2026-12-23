#!/usr/bin/env python3
"""Ein Befehl fuer die gesamte Auswertung:   .venv/Scripts/python eval/run_all.py

Liest results/<verfahren>/ und erzeugt alle Tabellen (results/_summary, paper/generated) und Abbildungen (figures/).
Fehlende Ergebnisse von Teammitgliedern werden gemeldet und uebersprungen.
  --analysis   zusaetzlich die Ursachenanalysen in analysis/ neu rechnen (ca. 2 min)
  --paper      zusaetzlich paper/main.pdf mit latexmk uebersetzen
"""
import argparse, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = [['eval/reference_map.py', 'eval/eval_trajectories.py'], ['eval/cloud_to_grid.py'], ['eval/compare_maps.py --sensitivity'],
          ['eval/plot_trajectories.py', 'eval/plot_maps.py', 'eval/plot_analysis.py', 'eval/paper_values.py',
           *(f'FIG_TARGET=folien eval/plot_{p}.py' for p in ('trajectories', 'maps', 'analysis'))]]
ANALYSIS = [['analysis/depth_bias.py --sequence cafe1-1', 'analysis/depth_bias.py --sequence cafe1-2', 'analysis/gt_frame_check.py', 'analysis/revisit_check.py']]


def step(cmd):
    words = cmd.split(); extra = dict(w.split('=') for w in words if '=' in w); words = [w for w in words if '=' not in w]
    r = subprocess.run([sys.executable, *words], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace', env={**os.environ, 'PYTHONIOENCODING': 'utf-8', **extra})
    return cmd, r.returncode, r.stdout, r.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--analysis', action='store_true'); ap.add_argument('--paper', action='store_true'); a = ap.parse_args(); t0 = time.time(); bad = []; missing = set()
    if a.analysis:
        sys.path.insert(0, str(ROOT / 'data')); from openloris import find_sequence
        try: find_sequence('cafe1-1'); find_sequence('cafe1-2')
        except FileNotFoundError as e: sys.exit(f'--analysis braucht cafe1-1 und cafe1-2. {e}')
    for stage in (ANALYSIS if a.analysis else []) + STAGES:                    # Schritte einer Stufe sind unabhaengig -> parallel
        with ThreadPoolExecutor(4) as ex:
            for cmd, rc, out, err in ex.map(step, stage):
                missing |= {l.strip() for l in out.splitlines() if '[FEHLT]' in l}
                print('\n'.join(l for l in out.splitlines() if '[FEHLT]' not in l), flush=True)
                if rc: bad.append(cmd); print(f'  FEHLER in {cmd}:\n' + '\n'.join(err.splitlines()[-8:]))
    if a.paper:
        r = subprocess.run(['latexmk', '-pdf', '-interaction=nonstopmode', '-halt-on-error', 'main.tex'], cwd=ROOT / 'paper', capture_output=True, text=True, errors='replace')
        print('== Paper: ' + ('paper/main.pdf erzeugt' if r.returncode == 0 else 'FEHLER, siehe paper/main.log')); bad += ['latexmk'] if r.returncode else []
    if missing: print('\n== Noch nicht vorhanden (uebersprungen)'); print('\n'.join('  ' + m for m in sorted(missing)))
    print(f'\nFertig in {time.time() - t0:.0f} s' + (f' - FEHLGESCHLAGEN: {", ".join(bad)}' if bad else ' - ohne Fehler')); sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
