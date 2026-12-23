# Arbeitsprotokoll

Wiedereinstieg: diese Datei lesen, dann `.venv\Scripts\python eval\run_all.py`.

## 23.12.2026
**Phase 0 – Bestandsaufnahme.** System, Datensatz, Logs und alte Ergebnisse geprüft (`STATUS_START.md`). RTAB-Map war bereits gebaut; neu gefunden und gelöst: Stack Overflow beim Graph-Export.

**Phase 1 – Datensatz.** `data/README_DATA.md`. Kontrollen: Vollständigkeit, Zeitversatz, Rauschen der Ground Truth, Bezugspunkt der Ground Truth (Laser statt `base_link`).

**Phase 2 – Verfahren.** RTAB-Map mit Standardwerten (`docs/METHODENWAHL.md`).

**Phase 3 – Läufe.** Hauptlauf, 300-Frame-Lauf, Parameterstudie (`experiments/`), Kontrollsequenz `cafe1-2`.
- Wiederholungen weichen höchstens 0,84 mm voneinander ab (nicht bitgleich).
- `maxdepth3`: Tracking ab Frame 1188 dauerhaft verloren. Lauf 1 liefert 70 % der Fahrt, Lauf 2 gar keine Posen.
- Fehler gefunden und behoben: Verluste wurden als „0 Inlier“ gezählt; RTAB-Map speichert verlorene Bilder aber nicht. Jetzt: Bilder ohne Pose. Der Hauptlauf hat 0 Verluste (Log: 0 Resets, 1708 von 1708 Posen).
- Paralleles Vorbereiten der Daten kollidierte (WinError 32); jetzt atomar mit Umbenennen.

**Phase 4 – Toolbox.** `eval/run_all.py`, ca. 20 s. Karten-F1 mit Zufallsniveau ergänzt, weil dichte Karten auch bei falscher Lage F1 ≈ 0,2 erreichen.

**Ursachenanalyse.** Skalenfehler → Tiefe systematisch zu kurz, ohne SLAM nachgewiesen (`analysis/depth_bias.py`), auf `cafe1-2` bestätigt.

**Phase 5 – Repo.** README, `requirements.txt`, Download-Skript (Hugging Face, weil die Google-Drive-Links nicht mehr gehen; nur die Teilabfrage ist getestet, nicht der ganze Download). Ablageformat für das Team mit synthetischen Daten in einer Kopie geprüft: Derselbe RTAB-Map-Lauf, als `d400_color` in schiefer Welt eingespeist, ergibt exakt dieselbe ATE (0,5298 m). LiDAR-Karten in verdrehter Welt werden richtig zurückgedreht (F1 = 1,00).

**Phase 6 – Paper.** `paper/main.tex`, Hauptteil mit Literatur genau 3 Seiten, Anhang 2 Seiten. Alle Messwerte kommen als Makros aus `eval/paper_values.py`.
- Formulierung korrigiert: Maßstab 1,15 heißt 13 % zu kurz (1 − 1/s), nicht 15 %. Beim Tiefenfehler ist die wahre Entfernung 10–13 % größer als die gemessene.

**Phase 7 – Folien.** `slides/praesentation.pptx` (10 Folien, Notizen), erzeugt mit `slides/build_slides.py`. `slides/make_media.py` erzeugt Bilder und eine Animation der Fahrt (`slides/media/`, nicht im Repo).

**Phase 8 – Selbstkontrolle.** Frischer Klon mit neuer Umgebung: alle Tabellen exakt gleich, auch nach `--analysis`. Abbruch bei fehlendem `cafe1-2` behoben. `analysis/output/revisit_check.json` enthält zusätzlich Werte aus der alten Datenbank vom 13.12., die nicht im Repo liegt; ohne sie fehlen nur diese beiden Einträge. Ergebnis: `FINAL_REPORT.md`.

**Nachtrag – Paper auf Englisch.** Text, Tabellen und Abbildungen umgestellt, RTAB-Map als Hauptverfahren begründet, DROID-SLAM nur noch in Tabelle I und zwei Textstellen. Messwerte unverändert. `FIG_TARGET=folien` erzeugt die deutschen Abbildungen in `figures/folien/`; die Folien selbst sind unverändert. Die deutsche Paper-Fassung liegt in der Git-Historie (`git show 5f922b0:paper/main.tex`).
