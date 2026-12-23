"""Zugriff auf OpenLORIS-Scene-Sequenzen im "package"-Format (PNG + TXT + YAML)."""
import os
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SEARCH = [os.environ.get('OPENLORIS_DIR', ''), ROOT / 'data/raw', Path.home() / 'Desktop']


def find_sequence(name='cafe1-1'):
    """Ordner mit color.txt, aligned_depth.txt, groundtruth.txt, sensors.yaml, trans_matrix.yaml."""
    for base in SEARCH:
        if not base:
            continue
        for p in (Path(base) / name, Path(base) / name / name):
            if (p / 'color.txt').is_file() and (p / 'groundtruth.txt').is_file():
                return p
    raise FileNotFoundError(f'{name} nicht gefunden. Erst "python data/download_openloris.py" ausfuehren '
                            'oder OPENLORIS_DIR setzen.')


def read_index(path):
    """[(Zeitstempel, relativer Pfad), ...]"""
    rows = [l.split() for l in Path(path).read_text().splitlines() if l.strip() and not l.startswith('#')]
    return [(float(r[0]), r[1]) for r in rows]


def read_table(path):
    return np.loadtxt(path, comments='#')


def K_color(seq):
    fs = cv2.FileStorage(str(Path(seq) / 'sensors.yaml'), cv2.FILE_STORAGE_READ)
    fx, cx, fy, cy = fs.getNode('d400_color_optical_frame').getNode('intrinsics').mat().ravel()   # Reihenfolge fx cx fy cy!
    fs.release()
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])


def transform(seq, parent, child):
    """T_parent<-child (4x4) aus trans_matrix.yaml."""
    fs = cv2.FileStorage(str(Path(seq) / 'trans_matrix.yaml'), cv2.FILE_STORAGE_READ)
    node = fs.getNode('trans_matrix')
    for i in range(node.size()):
        e = node.at(i)
        if e.getNode('parent_frame').string() == parent and e.getNode('child_frame').string() == child:
            M = e.getNode('matrix').mat().copy(); fs.release(); return M
    raise KeyError((parent, child))


def T_base_color(seq):
    return transform(seq, 'base_link', 'd400_color_optical_frame')
