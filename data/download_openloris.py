#!/usr/bin/env python3
"""OpenLORIS-Scene "cafe1-1" (und cafe1-2) herunterladen und nach data/raw/ entpacken.

  python data/download_openloris.py                      laedt cafe1-1_2-package.tar (7,5 GB), setzt Abbrueche fort
  python data/download_openloris.py --archive D:/x.tar   vorhandenes Archiv verwenden (.tar mit .7z darin, oder direkt .7z)
  python data/download_openloris.py --check              nur pruefen, ob die Sequenz vollstaendig ist

Quelle: https://github.com/lifelong-robotic-vision/OpenLORIS-Scene/blob/master/download.md (Hugging Face; die frueheren
Google-Drive-Links gelten laut dieser Seite seit Dezember 2025 nicht mehr). Lizenz: CC BY-ND 4.0, Daten nicht ins Repo legen.
"""
import argparse, sys, tarfile, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data.openloris import ROOT, find_sequence, read_index, read_table   # noqa: E402

URL = 'https://huggingface.co/datasets/shixuesong/openloris-scene/resolve/main/package/cafe1-1_2-package.tar'
SIZE = 7466711040
EXPECTED = {'cafe1-1': (1708, 2281), 'cafe1-2': (2698, 3605)}      # Farbbilder, GT-Posen
RAW = ROOT / 'data/raw'


def download(dst):
    have = dst.stat().st_size if dst.exists() else 0
    while have < SIZE:
        req = urllib.request.Request(URL, headers={'Range': f'bytes={have}-', 'User-Agent': 'python-urllib'})
        with urllib.request.urlopen(req, timeout=60) as r, open(dst, 'ab' if r.status == 206 else 'wb') as f:
            have = have if r.status == 206 else 0
            while block := r.read(1 << 20):
                f.write(block); have += len(block); print(f'\r  {have / 1e9:6.2f} / {SIZE / 1e9:.2f} GB', end='', flush=True)
    print()
    if have != SIZE: sys.exit(f'Dateigroesse {have} statt {SIZE}: Datei loeschen und neu laden.')


def extract_7z(path):
    import py7zr
    print(f'  entpacke {path.name} ...'); RAW.mkdir(parents=True, exist_ok=True)
    with py7zr.SevenZipFile(path) as z:
        if any(Path(n).is_absolute() or '..' in Path(n).parts for n in z.getnames()): sys.exit('Archiv enthaelt unzulaessige Pfade.')
        z.extractall(RAW)


def check(name):
    try: d = find_sequence(name)
    except FileNotFoundError: print(f'  {name}: nicht vorhanden'); return False
    n, m = EXPECTED[name]; ok = True
    for idx in ('color.txt', 'aligned_depth.txt'):
        rows = read_index(d / idx); missing = [f for _, f in rows if not (d / f).is_file()]
        ok &= len(rows) == n and not missing; print(f'  {name}/{idx}: {len(rows)} von {n} Eintraegen, {len(missing)} Dateien fehlen')
    g = len(read_table(d / 'groundtruth.txt')); ok &= g == m
    ok &= all((d / f).is_file() for f in ('sensors.yaml', 'trans_matrix.yaml', 'odom.txt'))
    print(f'  {name}: {g} von {m} GT-Posen -> {"VOLLSTAENDIG" if ok else "UNVOLLSTAENDIG"} ({d})'); return ok


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--archive', type=Path); ap.add_argument('--check', action='store_true'); ap.add_argument('--sequences', nargs='+', default=['cafe1-1'], choices=list(EXPECTED)); a = ap.parse_args()
    if not a.check:
        src = a.archive or RAW / 'cafe1-1_2-package.tar'
        if not a.archive: RAW.mkdir(parents=True, exist_ok=True); download(src)
        if src.suffix == '.7z': extract_7z(src)
        else:
            with tarfile.open(src) as t:
                for m in t.getmembers():
                    if any(m.name.endswith(f'{s}.7z') for s in a.sequences):
                        t.extract(m, RAW, filter='data'); extract_7z(RAW / m.name)
    sys.exit(0 if all([check(s) for s in a.sequences]) else 1)
