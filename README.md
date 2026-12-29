# EAR Lab: RTAB-Map auf OpenLORIS-Scene `cafe1-1`

Teil von Raffael Schinner im Gruppenvergleich von vier SLAM-Verfahren auf derselben Sequenz: RTAB-Map (Raffael), Open3D (Sameh), MRPT ICP (Ali), RBPF (Stefan).
Einsatz Autonomer Robotersysteme Lab, FH Technikum Wien. Betreuer: Simon Schwaiger.

**Ergebnis in einem Satz:** RTAB-Map verfolgt die ganze Fahrt ohne Verlust, schätzt den Weg aber 13 % zu kurz. Hauptursache ist nicht das SLAM-Verfahren, sondern die Tiefenkamera, die zu kurze Entfernungen misst.

| Abgabe | Datei |
|---|---|
| Paper (Englisch, 3 Seiten + Anhang) | [paper/main.pdf](paper/main.pdf) |
| Folien (Deutsch, mit Sprechernotizen) | [slides/praesentation.pptx](slides/praesentation.pptx) |
| Installation und Ausführung | [unten](#installation-und-ausführung) |
| Vorgehen, Probleme, Lösungen | [docs/ARBEITSPROTOKOLL.md](docs/ARBEITSPROTOKOLL.md) |

**Stand:** Der Teil RTAB-Map ist vollständig. Von Open3D liegt ein Lauf über 300 Bilder vor, MRPT ICP und RBPF fehlen noch. Ihre Stellen sind in Paper und Folien markiert.

## Vorgehen
1. **Verfahren wählen.** RTAB-Map liefert eine dichte Karte, läuft auf der CPU und ohne ROS, und seine Stufen lassen sich einzeln prüfen. → [docs/METHODENWAHL.md](docs/METHODENWAHL.md)
2. **Unter Windows bauen.** RTAB-Map 0.25.1 mit eigenem Patch für OpenLORIS und mehreren Build-Korrekturen. → [slam/raffael_rtabmap/README.md](slam/raffael_rtabmap/README.md)
3. **Datensatz prüfen.** Zeitstempel, Tiefenskala, Rauschen und Bezugspunkt der Ground Truth. → [data/README_DATA.md](data/README_DATA.md)
4. **SLAM rechnen.** Hauptlauf mit Standardwerten, danach Parameterstudie mit Wiederholungen und Kontrolle auf `cafe1-2`. → [experiments/](experiments/)
5. **Einheitlich auswerten.** ATE, RPE und Karten-F1 nach gleichen Regeln für alle Verfahren. → [docs/METHODIK_AUSWERTUNG.md](docs/METHODIK_AUSWERTUNG.md), Annahmen in [docs/ANNAHMEN.md](docs/ANNAHMEN.md)
6. **Fehlerursache suchen.** Tiefe ohne SLAM gemessen, korrigiert und auf der zweiten Fahrt gegengeprüft. → [analysis/](analysis/)

## Ergebnisse
Ganze Fahrt, 1708 Bilder, 26,8 m:

| Lauf | ATE (m) | RPE (m je 1 s) | Maßstab s | Abdeckung | Laufzeit | Karten-F1 |
|---|---|---|---|---|---|---|
| RTAB-Map, Standardwerte | 0,530 | 0,078 | 1,152 | 100 % | 69 s | 0,42 |
| RTAB-Map, Tiefe korrigiert | 0,151 | 0,038 | 1,032 | 100 % | 66 s | 0,59 |
| Radodometrie (Vergleichswert ohne SLAM) | 0,120 | 0,049 | 1,014 | 100 % | – | – |

s > 1 heißt: geschätzte Bahn zu kurz. Zufallsniveau des Karten-F1: rund 0,2. Alle Werte: [results/_summary/](results/_summary/).

![Trajektorien von RTAB-Map, RTAB-Map mit korrigierter Tiefe und Radodometrie über der Ground Truth](figures/folien/trajektorien_full.png)

*Trajektorien nach starrer Ausrichtung. RTAB-Map wendet rechts zu früh, die Bahn ist zu kurz.*

![Karte von RTAB-Map über der Referenzkarte](figures/folien/karte_overlay_raffael_rtabmap.png)

*Belegte Zellen von RTAB-Map (schwarz) über der Referenz (hell). Die Wände am rechten Ende sind verschoben.*

### Woher kommt der Fehler?
![Tiefenfehler über der Entfernung, gemessen ohne SLAM](figures/folien/tiefenfehler.png)

*Triangulierte gegen gemessene Tiefe, ohne SLAM. Zwischen 2,5 und 6 m ist die wahre Entfernung 10–13 % größer als die gemessene.*

- **Tiefe:** Ein Korrekturwert, geschätzt aus der Radodometrie auf `cafe1-1`, senkt die ATE von 0,530 auf 0,151 m. Derselbe Wert wirkt auch auf `cafe1-2` (0,483 → 0,160 m).
- **Loop Closure greift hier nicht:** Beim Wiederbesuch blickt die Kamera mindestens 122° anders, das Bildfeld umfasst nur 69°.
- **Grenzen:** eine kurze Fahrt, und die Referenzkarte nutzt dieselbe Kamera. Das Tiefenmodell ist eine Näherung.

## Installation und Ausführung
Voraussetzung: Windows, Python 3.12. Befehle in PowerShell im Projektordner.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python data\download_openloris.py
.venv\Scripts\python eval\run_all.py
```

- Der Download umfasst 7,5 GB. Liegt `cafe1-1` schon auf dem Desktop, wird es dort gefunden; ein anderer Ort geht mit `$env:OPENLORIS_DIR = "D:\daten"` (Ordner, der `cafe1-1` enthält).
- `run_all.py` erzeugt alle Tabellen und Abbildungen aus den gespeicherten SLAM-Ergebnissen (ca. 30 s). Mit `--analysis` rechnet es auch die Ursachenanalyse neu (braucht zusätzlich `cafe1-2`), mit `--paper` das PDF (braucht LaTeX mit `latexmk`).

SLAM selbst rechnen (RTAB-Map muss vorher [gebaut](slam/raffael_rtabmap/README.md) sein):

```powershell
.venv\Scripts\python slam\raffael_rtabmap\run_rtabmap.py --out results\raffael_rtabmap --tag full
```

## Ordner
| Ordner | Inhalt |
|---|---|
| `slam/raffael_rtabmap/` | Laufskripte, Konfigurationen, Patch und Build-Skripte |
| `data/` | Datensatzbeschreibung, Download, Lesefunktionen (Rohdaten nicht im Repo) |
| `experiments/` | Einzelläufe der Parameterstudie |
| `eval/` | Auswertung, Einstieg `run_all.py` |
| `analysis/` | Ursachenanalyse: Tiefenfehler, Bezugspunkt der Ground Truth, Wiederbesuche |
| `results/` | Trajektorien, Karten, Logs; `_summary/` Tabellen, `_reference/` Referenzkarte |
| `figures/` | Abbildungen für das Paper (Englisch), `figures/folien/` für die Folien (Deutsch) |
| `paper/`, `slides/` | Paper (LaTeX) und Präsentation |
| `docs/` | Arbeitsprotokoll, Methodenwahl, Annahmen, Auswertungsmethodik, Literatur |

Für das Team: So werden eigene Ergebnisse abgelegt → [docs/ERGEBNISSE_ABLEGEN.md](docs/ERGEBNISSE_ABLEGEN.md)

## Lizenzen
Datensatz OpenLORIS-Scene: CC BY-ND 4.0, Rohdaten liegen nicht im Repo. RTAB-Map: BSD-3-Klausel; der Patch steht unter derselben Lizenz.
