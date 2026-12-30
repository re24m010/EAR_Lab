"""Lesen von MRPT-icp-slam-Konfigurationen und -Ausgaben (MRPT 2.14.12).

Ausgabedateien von icp-slam (libs/apps/src/ICP_SLAM_App.cpp, Tag 2.14.12):
  log_estimated_path.txt   "%i %f %f %f": Schritt, x, y, Gier (eine Zeile je verarbeiteter Beobachtung bzw.
                           je Action/SF-Paar; im Observations-only-Format also 2 Zeilen je Scan)
  log_odometry_path.txt    gleiches Format, aufsummierte Odometrie
  log_times.txt            "%f %i": Kartenaufbauzeit je Schritt [ms], Kartengröße
  log_MemoryUsage.txt      "%u\t%lu": Schritt, Prozessspeicher [Byte]
  _finalmap_.simplemap     Keyframes (binär)
  _finalmaps_.txt_<Klasse>_<NN>...  je Karte der CMultiMetricMap; <Klasse> ist der Klassenname mit
      Namensraum, von fileNameStripInvalidChars bereinigt, z. B. "mrpt__maps__CSimplePointsMap"
      (am 27.11.2026 beobachtet):
      Punktkarte:     <präfix>.txt, "%f %f %f" x y z               (CPointsMap.h)
      Occupancy Grid: <präfix>.png + <präfix>_limits.txt           (COccupancyGridMap2D_io.cpp)

Grid-PNG (COccupancyGridMap2D_getAs.cpp, getAsImage mit verticalFlip=false):
Gridzeile y (y = 0 bei y_min) wird in Bildzeile (size_y − 1 − y) geschrieben, das Bild hat also die
normale Kartenausrichtung (+y nach oben, erste Bildzeile = y_max). Grauwert = 255 · p, p ist der
MRPT-Zellwert (1 = frei, 0 = belegt, 0,5 = unbeobachtet).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _ohne_kommentar(wert: str) -> str:
    """MRPT-.ini-Dateien verwenden '//' für Kommentare am Zeilenende (siehe offizielle Demo-Konfigurationen)."""
    i = wert.find("//")
    return (wert[:i] if i >= 0 else wert).strip()


def read_mrpt_ini(path: Path) -> dict[str, dict[str, str]]:
    """Einfacher Leser für MRPT-.ini-Dateien: [Sektion], Schlüssel = Wert, Kommentare mit '#', ';' und '//'.

    Werte dürfen Leerzeichen enthalten (z. B. Dateipfade). Doppelte Schlüssel lösen ValueError aus.
    """
    sektionen: dict[str, dict[str, str]] = {}
    aktuell: dict[str, str] | None = None
    for nr, roh in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        zeile = roh.strip()
        if not zeile or zeile.startswith(("#", ";", "//")):
            continue
        if zeile.startswith("[") and zeile.endswith("]"):
            aktuell = sektionen.setdefault(zeile[1:-1].strip(), {})
            continue
        if "=" not in zeile:
            raise ValueError(f"{path}:{nr}: Zeile nicht lesbar: {roh!r}")
        if aktuell is None:
            raise ValueError(f"{path}:{nr}: Schlüssel außerhalb einer Sektion")
        schluessel, wert = zeile.split("=", 1)
        schluessel = schluessel.strip()
        if schluessel in aktuell:
            raise ValueError(f"{path}:{nr}: doppelter Schlüssel {schluessel!r}")
        aktuell[schluessel] = _ohne_kommentar(wert)
    return sektionen


def ini_diff(a: dict[str, dict[str, str]], b: dict[str, dict[str, str]]) -> dict:
    """Unterschiede zweier gelesener .ini-Dateien: geänderte/hinzugefügte/entfernte Schlüssel je Sektion."""
    out: dict = {"changed": {}, "added": {}, "removed": {}}
    for sek in sorted(set(a) | set(b)):
        sa, sb = a.get(sek, {}), b.get(sek, {})
        for k in sorted(set(sa) | set(sb)):
            if k in sa and k in sb and sa[k] != sb[k]:
                out["changed"][f"{sek}.{k}"] = [sa[k], sb[k]]
            elif k in sb and k not in sa:
                out["added"][f"{sek}.{k}"] = sb[k]
            elif k in sa and k not in sb:
                out["removed"][f"{sek}.{k}"] = sa[k]
    return out


def load_step_log(path: Path) -> np.ndarray:
    """log_estimated_path.txt / log_odometry_path.txt -> (n, 4)-Array: Schritt, x, y, Gier."""
    zeilen = [ln.split() for ln in Path(path).read_text().splitlines() if ln.strip()]
    return np.array(zeilen, dtype=float).reshape(-1, 4)


def find_map_files(out_dir: Path) -> dict[str, list[Path]]:
    """Findet die von CMultiMetricMap::saveMetricMapRepresentationToFile geschriebenen Kartendateien.

    Das Muster erlaubt Klassennamen mit und ohne (bereinigten) Namensraum."""
    d = Path(out_dir)
    return {
        "points": sorted(d.glob("_finalmaps_.txt_*CSimplePointsMap_*.txt")),
        "grid_png": sorted(d.glob("_finalmaps_.txt_*COccupancyGridMap2D_*.png")),
        "grid_limits": sorted(d.glob("_finalmaps_.txt_*COccupancyGridMap2D_*_limits.txt")),
    }


@dataclass
class GridMap:
    """Occupancy Grid in MRPT-Konvention. cells[iy, ix]: iy = 0 bei y_min (nicht Bildreihenfolge)."""

    cells: np.ndarray          # float, MRPT-Zellwert p in [0, 1] (1 = frei, 0 = belegt)
    x_min: float
    x_max: float
    y_min: float
    y_max: float

    @property
    def size_y(self) -> int:
        return self.cells.shape[0]

    @property
    def size_x(self) -> int:
        return self.cells.shape[1]

    @property
    def resolution_x(self) -> float:
        return (self.x_max - self.x_min) / self.size_x

    @property
    def resolution_y(self) -> float:
        return (self.y_max - self.y_min) / self.size_y

    def cell_center(self, ix: int, iy: int) -> tuple[float, float]:
        return (self.x_min + (ix + 0.5) * self.resolution_x, self.y_min + (iy + 0.5) * self.resolution_y)


def load_grid(png: Path, limits: Path) -> GridMap:
    from PIL import Image

    bild = np.asarray(Image.open(png).convert("L"), dtype=np.float64) / 255.0
    grenzen = np.loadtxt(limits, comments="%").ravel()
    if grenzen.size != 4:
        raise ValueError(f"{limits}: 4 Werte [x_min x_max y_min y_max] erwartet, gefunden {grenzen}")
    # Bildzeile 0 = y_max  ->  spiegeln, damit cells[0] = y_min
    return GridMap(cells=bild[::-1].copy(), x_min=float(grenzen[0]), x_max=float(grenzen[1]),
                   y_min=float(grenzen[2]), y_max=float(grenzen[3]))


def classify_grid(cells: np.ndarray) -> dict[str, int]:
    """Beschreibende Zellklassen aus dem 8-Bit-Export: unbeobachtet = 0,5 (Grauwert 127/128),
    belegt = p < 0,5, frei = p > 0,5. (Eine Schwelle für den Vergleich wird später mit der Gruppe vereinbart.)"""
    px = np.rint(cells * 255.0)
    unbeobachtet = (px == 127) | (px == 128)
    belegt = px < 127
    frei = px > 128
    return {"cells": int(cells.size), "unobserved": int(unbeobachtet.sum()),
            "occupied_p_lt_0.5": int(belegt.sum()), "free_p_gt_0.5": int(frei.sum())}
