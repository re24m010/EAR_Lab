"""Binärformat von MRPT-2.14.12-Rawlogs: Schreiben und Lesen der benötigten Klassen.

Grundlage ist der Quellcode von MRPT 2.14.12 (Tag ``2.14.12`` auf GitHub):

* ``libs/serialization/src/CArchive.cpp`` – ``CArchive::WriteObject``:
  1 Byte (Länge des Klassennamens | 0x80), Klassenname (ohne Nullbyte),
  1 Byte Version, Objektdaten, Endmarke ``0x88``. Eingebettete Objekte
  (z. B. ``sensorPose``) werden genauso geschrieben. Zeitstempel: ``uint64``
  (100-ns-Ticks seit 1601-01-01), Zeichenketten: ``uint32``-Länge + Bytes,
  ``bool``: 1 Byte. Alle Zahlen little-endian.
* ``libs/obs/src/CObservation2DRangeScan.cpp`` (Version 7)
* ``libs/obs/src/CObservationOdometry.cpp`` (Version 2)
* ``libs/poses/src/CPose3D.cpp`` (Version 3: x, y, z + 3×3-Rotationsmatrix zeilenweise, alles double)
* ``libs/poses/src/CPose2D.cpp`` (Version 1: x, y, phi als double)

Das Format wurde am 27.11.2026 an einem von MRPT selbst geschriebenen Rawlog
(RawLogViewer-CARMEN-Import, ``corridor1-3_test20.rawlog``) überprüft:
Klassennamen mit Namensraum, Versionen, Feldfolge und Endmarken stimmen überein.
Ein Rawlog im Observations-only-Format ist einfach eine Folge solcher Objekte;
MRPT liest es über ``CFileGZInputStream`` (gzip-komprimiert oder unkomprimiert).
"""

from __future__ import annotations

import gzip
import struct
from pathlib import Path

import numpy as np

KLASSE_SCAN = "mrpt::obs::CObservation2DRangeScan"
KLASSE_ODOMETRIE = "mrpt::obs::CObservationOdometry"
KLASSE_POSE3D = "mrpt::poses::CPose3D"
KLASSE_POSE2D = "mrpt::poses::CPose2D"
VERSION = {KLASSE_SCAN: 7, KLASSE_ODOMETRIE: 2, KLASSE_POSE3D: 3, KLASSE_POSE2D: 1}
ENDMARKE = 0x88

# MRPT-Zeit: 100-ns-Ticks seit 1601-01-01 (libs/core/src/Clock.cpp); Unix-Epoche 1970 entspricht:
TICKS_UNIX_EPOCHE = 116444736000000000
# Standardwert von CObservation2DRangeScan::stdError (CObservation2DRangeScan.h), wie beim CARMEN-Import
STD_ERROR_STANDARD = np.float32(0.01)


# ---------------------------------------------------------------- Zeit
def ns_zu_ticks(stamp_ns: int) -> int:
    """Unix-Zeit in ns -> MRPT-Ticks (100 ns). Abgeschnitten (nicht gerundet): Verlust < 100 ns."""
    stamp_ns = int(stamp_ns)
    if stamp_ns < 0:
        raise ValueError("negative Zeitstempel werden nicht unterstützt")
    return stamp_ns // 100 + TICKS_UNIX_EPOCHE


def ticks_zu_ns(ticks: int) -> int:
    return (int(ticks) - TICKS_UNIX_EPOCHE) * 100


# ---------------------------------------------------------------- Schreiben
def _objekt(klasse: str, daten: bytes) -> bytes:
    name = klasse.encode("ascii")
    if len(name) > 0x7F:
        raise ValueError("Klassenname zu lang")
    return bytes([len(name) | 0x80]) + name + bytes([VERSION[klasse]]) + daten + bytes([ENDMARKE])


def _zeichenkette(text: str) -> bytes:
    b = text.encode("ascii")
    return struct.pack("<I", len(b)) + b


def rotation_gier(gier: float) -> np.ndarray:
    """Rotationsmatrix Rz(gier) wie CPose3D::rebuildRotationMatrix bei Nick- und Rollwinkel 0."""
    c, s = np.cos(gier), np.sin(gier)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def pose3d_bytes(x: float, y: float, z: float, gier: float) -> bytes:
    rot = rotation_gier(gier)
    return _objekt(KLASSE_POSE3D, struct.pack("<3d", x, y, z) + struct.pack("<9d", *rot.ravel()))


def pose2d_bytes(x: float, y: float, phi: float) -> bytes:
    return _objekt(KLASSE_POSE2D, struct.pack("<3d", x, y, phi))


def scan_bytes(*, entfernungen: np.ndarray, gueltig: np.ndarray, oeffnungswinkel: np.float32,
               max_reichweite: np.float32, sensor_gier: float, ticks: int, label: str) -> bytes:
    """CObservation2DRangeScan, Version 7 (Feldfolge aus serializeTo)."""
    r = np.ascontiguousarray(entfernungen, dtype="<f4")
    v = np.ascontiguousarray(gueltig, dtype=bool).astype("i1")
    if r.shape != v.shape or r.ndim != 1:
        raise ValueError("Entfernungen und Gültigkeitsmaske müssen gleich lange Vektoren sein")
    daten = (struct.pack("<f?f", np.float32(oeffnungswinkel), True, np.float32(max_reichweite))  # rightToLeft = true
             + pose3d_bytes(0.0, 0.0, 0.0, sensor_gier)
             + struct.pack("<I", r.size) + r.tobytes() + v.tobytes()
             + struct.pack("<f", STD_ERROR_STANDARD)
             + struct.pack("<Q", ticks)
             + struct.pack("<f", 0.0)                 # beamAperture
             + _zeichenkette(label)
             + struct.pack("<d", 0.0)                 # deltaPitch
             + struct.pack("<?", False))              # keine Intensitäten
    return _objekt(KLASSE_SCAN, daten)


def odometrie_bytes(*, x: float, y: float, phi: float, ticks: int, label: str) -> bytes:
    """CObservationOdometry, Version 2: absolute Odometriepose, ohne Encoder und ohne Geschwindigkeiten."""
    daten = (pose2d_bytes(x, y, phi) + _zeichenkette(label) + struct.pack("<Q", ticks)
             + struct.pack("<?", False)                # hasEncodersInfo
             + struct.pack("<?", False))               # hasVelocities
    return _objekt(KLASSE_ODOMETRIE, daten)


def schreibe_gzip(pfad: Path, objekte: list[bytes]) -> None:
    """gzip ohne Zeitstempel und Dateinamen im Header -> reproduzierbare Prüfsumme."""
    with open(pfad, "xb") as roh, gzip.GzipFile(filename="", mode="wb", fileobj=roh, mtime=0) as gz:
        for o in objekte:
            gz.write(o)


# ---------------------------------------------------------------- Lesen
class FormatFehler(ValueError):
    pass


class _Leser:
    def __init__(self, daten: bytes, pos: int = 0):
        self.d, self.p = daten, pos

    def nimm(self, fmt: str):
        werte = struct.unpack_from(fmt, self.d, self.p)
        self.p += struct.calcsize(fmt)
        return werte if len(werte) > 1 else werte[0]

    def bytes_(self, n: int) -> bytes:
        if self.p + n > len(self.d):
            raise FormatFehler("unerwartetes Dateiende")
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def zeichenkette(self) -> str:
        return self.bytes_(self.nimm("<I")).decode("ascii")

    def kopf(self) -> tuple[str, int]:
        laenge = self.d[self.p]
        if not laenge & 0x80:
            raise FormatFehler(f"altes oder unbekanntes Objektformat an Position {self.p}")
        self.p += 1
        name = self.bytes_(laenge & 0x7F).decode("ascii")
        version = self.d[self.p]
        self.p += 1
        return name, version

    def endmarke(self, klasse: str) -> None:
        if self.d[self.p] != ENDMARKE:
            raise FormatFehler(f"Endmarke fehlt nach {klasse} an Position {self.p}")
        self.p += 1

    def objekt(self) -> dict:
        start = self.p
        klasse, version = self.kopf()
        if klasse not in VERSION:
            raise FormatFehler(f"nicht unterstützte Klasse {klasse!r} an Position {start}")
        o: dict = {"klasse": klasse, "version": version, "start": start}
        if klasse == KLASSE_POSE3D:
            o["xyz"] = self.nimm("<3d")
            o["rot"] = np.array(self.nimm("<9d")).reshape(3, 3)
        elif klasse == KLASSE_POSE2D:
            o["x"], o["y"], o["phi"] = self.nimm("<3d")
        elif klasse == KLASSE_SCAN:
            o["oeffnungswinkel"], o["rechts_nach_links"], o["max_reichweite"] = self.nimm("<f?f")
            o["sensor_pose"] = self.objekt()
            n = self.nimm("<I")
            o["entfernungen"] = np.frombuffer(self.bytes_(4 * n), "<f4").copy()
            o["gueltig"] = np.frombuffer(self.bytes_(n), "i1").copy()
            o["std_error"] = self.nimm("<f")
            o["ticks"] = self.nimm("<Q")
            o["beam_aperture"] = self.nimm("<f")
            o["label"] = self.zeichenkette()
            o["delta_pitch"] = self.nimm("<d")
            o["hat_intensitaet"] = self.nimm("<?")
            if o["hat_intensitaet"]:
                o["intensitaet"] = np.frombuffer(self.bytes_(4 * n), "<i4").copy()
        elif klasse == KLASSE_ODOMETRIE:
            o["odometrie"] = self.objekt()
            o["label"] = self.zeichenkette()
            o["ticks"] = self.nimm("<Q")
            o["hat_encoder"] = self.nimm("<?")
            if o["hat_encoder"]:
                o["encoder"] = self.nimm("<2i")
            o["hat_geschwindigkeit"] = self.nimm("<?")
            if o["hat_geschwindigkeit"]:
                o["geschwindigkeit"] = self.nimm("<3d")
        self.endmarke(klasse)
        return o


def entpacke(pfad: Path) -> bytes:
    roh = Path(pfad).read_bytes()
    return gzip.decompress(roh) if roh[:2] == b"\x1f\x8b" else roh


def lese_objektfolge(pfad: Path) -> list[dict]:
    """Liest ein Observations-only-Rawlog vollständig; Fehler bei Restbytes oder unbekannten Klassen."""
    d = entpacke(pfad)
    return lese_objektfolge_bytes(d)


def lese_objektfolge_bytes(d: bytes) -> list[dict]:
    leser = _Leser(d)
    objekte = []
    try:
        while leser.p < len(d):
            objekte.append(leser.objekt())
    except (struct.error, IndexError) as e:
        raise FormatFehler(f"Datei endet mitten in einem Objekt (Position {leser.p}): {e}") from e
    return objekte


def lese_scans_an_kopfpositionen(pfad: Path) -> list[dict]:
    """Findet alle Laserscan-Objekte in einem beliebigen Rawlog (auch Actions/SF-Format) über ihren
    Objektkopf und liest sie. Dient zur Kalibrierung des Lesers an einer von MRPT geschriebenen Datei."""
    d = entpacke(pfad)
    kopf = bytes([len(KLASSE_SCAN) | 0x80]) + KLASSE_SCAN.encode("ascii")
    scans, start = [], 0
    while (i := d.find(kopf, start)) >= 0:
        scans.append(_Leser(d, i).objekt())
        start = i + 1
    return scans
