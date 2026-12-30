# MRPT unter Windows: Installationsprüfung und Konvertierungsweg (Phase 3)

Stand: 09.10.2026. Status: **MRPT 2.14.12 installiert und geprüft** (Abschnitt 0). 20-Scan-CARMEN-Testdatei erzeugt;
Import und Validierung siehe Abschnitt 6.

Aktualisiert 27.11.2026: Occupancy-Grid-Anforderung, freigegebene Konfigurationen A (Baseline) und B (+ Grid),
Werkzeuge für Lauf und Vergleich – Abschnitt 9. CARMEN-Rawlog für icp-slam nicht verwendbar (9.8); eigener
Observations-only-Writer, Validierung und erste Ergebnisse der Läufe A und B (200 Scans) – Abschnitt 10.

## 0. Ergebnis der Installationsprüfung (nach der Installation durch den Nutzer)

Reproduzierbar mit `python src/check_mrpt_install.py`; Ergebnis in `results/mrpt_install/install_check.{json,md}`.

| Prüfung | Ergebnis |
|---|---|
| Version | `version_prefix.txt` = 2.14.12; `rawlog-edit --version`: „MRPT 2.14.12 - Sources timestamp: 2025-08-31 09:14:07 UTC“ |
| Programme | `icp-slam.exe`, `rawlog-edit.exe`, `RawLogViewer.exe` vorhanden (bin/: 32 exe, 83 dll) |
| Start `icp-slam` | lädt alle DLLs, meldet MRPT 2.14.12. Hat **kein `--help`** (Argument wird als INI-Datei interpretiert) und wartet bei Fehlern auf einen Tastendruck („Press any key“) → automatisierte Läufe mit leerer Standardeingabe starten |
| Start `rawlog-edit` | `--version`/`--help` funktionieren (Exit-Code 1 ist das TCLAP-Standardverhalten) |
| Start `RawLogViewer` | Fenster „RawlogViewer - Part of the MRPT project“, 33 MRPT-Module geladen (u. a. mitgelieferte VC++-Runtime aus `bin\`), sauber beendet |
| DLL-Abhängigkeiten | statische Import- und Delay-Import-Tabellen rekursiv aufgelöst: icp-slam 35, rawlog-edit 35, RawLogViewer 32 mitgelieferte DLLs, alle x64, **keine fehlende Abhängigkeit** |
| Beispielkonfigurationen | `share/mrpt/config_files/icp-slam/`: icp-slam_demo_classic.ini, _LM, _classic_gridmatch, _voxelmap, _with_octomap, icp-gas-mapping.ini |
| PATH (Machine/User) | **unverändert** gegenüber `pre_install_state.json`, kein MRPT-Eintrag |
| Startmenü | keine Einträge |
| Registry | `HKLM\SOFTWARE\WOW6432Node\...\Uninstall\mrpt-2.14.12` und `HKLM\SOFTWARE\WOW6432Node\Jose Luis Blanco Claraco\mrpt-2.14.12` (32-Bit-Ansicht, typisch für NSIS) – erwartet |
| Beobachtung | 318 `.cpp`- und 1817 `.h`-Dateien installiert (Header gehören zu „Libraries“; die `.cpp` stammen vermutlich aus der Komponente „Unspecified“). Funktional unerheblich, `tools/` ist nicht versioniert |

### Für die Validierung relevante Werkzeug-Eigenschaften (Quellcode 2.14.12)

* Strahlwinkel: `−aperture/2 + i·aperture/(N−1)` bei `rightToLeft` (`libs/obs/src/CSinCosLookUpTableFor2DScans.cpp`).
* `rawlog-edit --export-2d-scans-txt` bricht bei Beobachtungen **ohne Sensor-Label** ab
  (`libs/apps/src/rawlog-edit_export_txt.cpp`); der RawLogViewer-CARMEN-Import setzt kein Label → nicht verwendbar.
* `rawlog-edit --export-odometry-txt` exportiert nur `CObservationOdometry`, nicht die vom Import erzeugten
  `CActionRobotMovement2D` → nicht verwendbar.
* Stattdessen: RawLogViewer „Generate odometry and laser text files…“ (`OnGenOdoLaser`): Odometrie-Inkremente
  (`%f`), Distanzen (`%f`, ungültig = 0), Zeiten und Sensorposen; dazu `rawlog-edit --info` und `--list-timestamps`
  (Zeit `std::fixed`, 6 Nachkommastellen).

## 1. Installer: Version, Herkunft, Integrität

| Prüfung | Ergebnis |
|---|---|
| Datei | `tools/_download/mrpt-branch-develop.exe`, 129 121 434 Bytes |
| Quelle | https://github.com/MRPT/mrpt/releases/tag/Windows-nightly-builds, hochgeladen von `jlblancoc` (MRPT-Hauptentwickler) |
| SHA-256 | `c01759449335267ef21f43b574da1290f3accea78cfa83dae52ae5bfb8715b4e`; stimmt mit dem GitHub-Asset-Digest überein und wurde vor der Installation erneut geprüft |
| Build | `2.14.12-develop-build5130`, Zeitstempel 2025-08-31, Commit `e0669f41abf9841861eacbb587e468527eb82ea4` (GitHub: *verified*) |
| Version | `version_prefix.txt` = 2.14.12; Release-Tag `2.14.12` = Merge genau dieses Commits → **MRPT 2.14.12** |
| Digitale Signatur | **keine** (Authenticode: NotSigned) |
| Typ | NSIS (CMake/CPack), Manifest `requireAdministrator` → UAC-Abfrage nötig |
| Mark-of-the-Web | nicht vorhanden (Download per curl) |

Der Inhalt wurde **ohne Ausführung** ermittelt: Der NSIS-Header-Block wurde mit Pythons `lzma` (LZMA1, raw) dekomprimiert,
und die Zeichenketten wurden ausgewertet. Das Analyseartefakt liegt in `tools/_download/mrpt-branch-develop.exe.nsis_header.bin`.

**Enthalten:** 33 Programme, u. a. `icp-slam.exe`, `rawlog-edit.exe`, `RawLogViewer.exe`. Dazu alle MRPT-, wxWidgets-3.1.3- und
OpenCV-4.11-DLLs, eine eigene VC++-Runtime in `bin\` und die Beispielkonfigurationen
`share\mrpt\config_files\icp-slam\*.ini` (u. a. `icp-slam_demo_classic.ini`).

**Nicht enthalten:** `carmen2rawlog.exe` (nur Quellcode) und Python-Bindings (`pymrpt`, nur Dokumentation).

## 2. Systemänderungen durch die Installation

| Änderung | Details |
|---|---|
| Rechte | Administrator (UAC), Herausgeber „Unbekannt“ |
| Dateien | nur im gewählten Zielordner |
| Registry | `...\CurrentVersion\Uninstall\mrpt-2.14.12` (+ `\Components\*`), `Software\Jose Luis Blanco Claraco\mrpt-2.14.12` |
| PATH | optional (all users / current user), **gewählt: nicht hinzufügen** |
| Startmenü | optional, **gewählt: „Do not create shortcuts“** |
| Dienste, Treiber, Sicherheitseinstellungen | keine |
| Deinstallation | `tools\MRPT\Uninstall.exe` |

Vorzustand gesichert in `tools/install_logs/pre_install_state.json`: keine MRPT-Einträge in PATH (Machine/User), Registry oder Startmenü;
Zielordner existierte nicht.

## 3. Installationsanleitung (manuell, durch den Nutzer)

1. `tools\_download\mrpt-branch-develop.exe` starten → UAC mit *Ja* bestätigen.
   **Falls SmartScreen blockiert: abbrechen, nicht umgehen.**
2. Welcome → *Next*; License (BSD-3) → *I Agree*.
3. Install Options: **„Do not add mrpt to the system PATH“**, kein Desktop-Icon.
4. Install Location: `tools\MRPT`.
5. Start Menu Folder: **„Do not create shortcuts“**.
6. Components: **Apps, Libraries, Unspecified** behalten; **App_sources, Library_sources** abwählen.
7. *Install* → *Finish*.

**Nach der Installation geplant:** `icp-slam.exe --help`, `rawlog-edit.exe --help`, Start von RawLogViewer;
rekursive DLL-Abhängigkeitsprüfung (Python-PE-Parser, nur Standardbibliothek); Vergleich von PATH, Registry und Startmenü gegen den Vorzustand.

## 4. Konvertierung: offizielle Import-Möglichkeiten

| Programm | Import | Bewertung |
|---|---|---|
| `carmen2rawlog.exe` | CARMEN → Rawlog | nicht im Windows-Installer |
| `rawlog-edit.exe` | keine (nur Export, Filter, Info) | ungeeignet |
| `RawLogViewer.exe` | File → Import → „a CARMEN log…“ (außerdem MOOS-alog, RTL, Bremen-DLR) | **geeignet, mit Gegenmaßnahmen** |
| `gps2rawlog`, `ros-map-yaml2mrpt` | GPS bzw. Karten | ungeeignet |

### RawLogViewer-CARMEN-Import (Quellcode 2.14.12, `apps/RawLogViewer/main_imports_exports.cpp`, `OnImportCARMEN`)

| Verhalten im Code | Problem für corridor1-3 | Gegenmaßnahme (in der CARMEN-Datei) |
|---|---|---|
| nur `FLASER`/`RLASER`; `aperture = π` fest | 720 Strahlen umfassen 179,75° → Winkelskalierung 0,14 % falsch (bis 0,25° am Rand) | **721 Strahlen** schreiben, Strahl 721 (+90°) ungültig → Abstand π/720 = 0,25° exakt |
| `sensorPose = (0,0,0)` fest | Extrinsik nicht angebbar | Odometrie in den **Laser-Frame** transformieren: `odom_laser = odom_base ⊕ T_base_laser` (2D exakt) → ICP schätzt Laserposen, vergleichbar mit `/gt` (Interpretation `laser`) |
| Zeitstempel als `float` gelesen (`mrpt::Clock::fromDouble`) | bei Unix-Zeit ≈ 1,56·10⁹ s nur **128 s Auflösung** | **relative Zeit** t − t₀ schreiben (≈ 8 µs Auflösung bei 70 s); t₀ in der Zuordnungstabelle |
| gültig nur, wenn r < max. Reichweite (Dialog, Standard 30) | `+inf` ist in CARMEN nicht darstellbar | ungültige Strahlen als Wert ≥ max. Reichweite; im Dialog **60** eingeben |
| erstes Odometrie-Tripel nach den Distanzen = Odometrie; letztes Token = Zeitstempel | – | beide Posen-Tripel = Laser-Frame-Odometrie; beide Zeitstempel = relative Zeit |
| erzeugt Actions/SensoryFrames (`CActionRobotMovement2D`, Standard-Rauschmodell) | – | von `icp-slam` unterstützt; Rauschmodell dokumentieren |
| nur GUI | manueller Schritt | Klickfolge dokumentieren; SHA-256 jeder erzeugten Datei festhalten |

**Empfehlung:** Primärer Weg ist der RawLogViewer-Import. Python erzeugt nur die CARMEN-Textdatei; das Binärformat schreibt MRPT selbst.
Ein eigener Python-Rawlog-Writer bleibt die Rückfallebene (Format im Quellcode 2.14.12 geprüft: `CArchive::WriteObject`,
`CObservation2DRangeScan` v7, `CObservationOdometry` v2, `CPose3D` v3, `CPose2D` v1). **Noch nicht freigegeben.**

### Geplante Validierung (zuerst Mini-Datensatz mit 20 Scans, dann 200)

| Prüfgegenstand | Werkzeug | Kriterium |
|---|---|---|
| Format, Anzahl, Typen | `rawlog-edit --info` | 20 Actions + 20 SensoryFrames mit je 1 Scan |
| Reihenfolge, Zeit | `rawlog-edit --list-timestamps` | monoton, = t − t₀ (< 10 µs) |
| 721 Strahlen, Gültigkeit | `rawlog-edit --export-2d-scans-txt` | Distanzen float32-genau, Ungültig-Markierungen identisch, Strahl 721 ungültig |
| Odometrie, Zuordnung | RawLogViewer „Generate odometry and laser text files…“ bzw. `rawlog-edit`-Export | Inkremente = Laser-Frame-Odometrie-Inkremente (< 1e-6) |
| Geometrie | eigener Vergleich | MRPT-Scanpunkte gegen eigene Punkte im Laser-Frame (< 1 mm) |

Danach: 200 Scans (0–5 s; kein GT-Sprung, aber ein doppelter Odometrie-Schritt bei 4,52 s) und der erste `icp-slam`-Lauf mit der
offiziellen `icp-slam_demo_classic.ini` (nur Pfade angepasst, Kopie in `config/`).

## 6. Validierte 20-Scan-Testdatei (09.10.2026)

### 6.1 Erzeugung

```powershell
.\.venv\Scripts\python.exe src\carmen_export.py --count 20 --name corridor1-3_test20
```

| Eigenschaft | Wert |
|---|---|
| Scans | Index 1–20 (Scan 0 liegt vor dem ersten Odometrie-Zeitstempel; keine Extrapolation) |
| Zeitbezug | t0 = 1560200074237828751 ns (Scan 1); geschrieben wird t − t0, Dauer 0,4744 s |
| Strahlen | 721 = 720 Original + 1 ungültiger Strahl bei +90°; max. Winkelabweichung zum MRPT-Modell 6,8·10⁻⁸ rad |
| Ungültig | `+inf` → `60` (= max. Reichweite im Importdialog) |
| Odometrie | /odom (base_link) auf Scanzeitpunkte interpoliert, mit T_base_laser = (0,1435 m; −0,0964 m; 0,112°) in den Laser-Frame transformiert |
| GT im Block | für alle 20 Scans vorhanden; keine GT-Sprünge, kein doppelter Odometrie-Schritt im Block |
| CARMEN-Datei | `corridor1-3_test20.carmen.log`, SHA-256 `10a93b03bf93fc73…` (vollständig in `_meta.json`) |

### 6.2 Import (manuell, RawLogViewer 2.14.12)

1. File → Import → „a CARMEN log…“ → `corridor1-3_test20.carmen.log`; Dialog „Maximum valid laser range“ = **60**
2. File → Save as… → `corridor1-3_test20.rawlog` (29 140 B, SHA-256 `f5bae1c0ac5c2a81c9f659a24fa6753bb5cf986374d8b2471c923f5166de62f5`)
3. File → Open… → gespeicherte Datei erneut laden (Export aus der Datei, nicht aus dem Arbeitsspeicher)
4. Tools → „Generate odometry and laser text files…“ → Zielordner `results/rawlog/corridor1-3_test20/`

### 6.3 Validierung

```powershell
.\.venv\Scripts\python.exe src\validate_rawlog.py --name corridor1-3_test20
```

Ergebnis: **18/18 Prüfungen bestanden** (`results/rawlog/corridor1-3_test20/corridor1-3_test20_validation.{json,md}`).

| Prüfung | Werkzeug | Ergebnis |
|---|---|---|
| CARMEN-Datei unverändert | SHA-256 | ok |
| Objektanzahl / Format | `rawlog-edit --info` | 40 Objekte (20 Actions + 20 SensoryFrames), Actions/SF-Format |
| Zeitstempel: Anzahl, Klasse, Wert, Reihenfolge | `rawlog-edit --list-timestamps` | 20 × `mrpt::obs::CObservation2DRangeScan`, max. Abweichung 0,0 s, streng monoton |
| Laser: Form | RawLogViewer-Export | 20 × 721 |
| Gültigkeitsmaske | RawLogViewer-Export | 0 Abweichungen (11 430 gültige Strahlen) |
| Distanzen | RawLogViewer-Export | max. Abweichung 4,96·10⁻⁷ m (Rundung der 6-stelligen Ausgabe) |
| Zusatzstrahl +90° | RawLogViewer-Export | in allen Scans ungültig |
| Geometrie | MRPT-Strahlmodell + exportierte Distanzen vs. Originalwinkel/-distanzen | max. Punktabweichung 1,15·10⁻⁶ m (bis 19,98 m Distanz) |
| Laser-Zeiten | RawLogViewer-Export | max. Abweichung 0,0 s |
| Sensorpose | RawLogViewer-Export | (0, 0, 0), wie vom Import festgelegt |
| Odometrie-Inkremente | RawLogViewer-Export | 20 × 3, erstes Inkrement 0, max. Abweichung 5,0·10⁻⁷ (m bzw. rad) |
| Aufsummierte Odometrie | aus den exportierten Inkrementen | max. Positionsabweichung 2,6·10⁻⁶ m auf 0,608 m Weg |

**Toleranzen:** Distanzen 1·10⁻⁶ m und Odometrie 2·10⁻⁶ (die Exporte geben 6 Nachkommastellen aus, Rundungsfehler ≤ 5·10⁻⁷);
Zeit 2·10⁻⁶ s (float32-Parsing der relativen Zeit < 1·10⁻⁷ s plus Ausgaberundung); Geometrie 1·10⁻⁵ m.

### 6.4 Befunde während der Validierung

1. **Klassenname:** Der erste Lauf meldete 1 Fehler (`timestamps_classes`). Ursache war meine Erwartung
   `CObservation2DRangeScan`; MRPT 2.x gibt den Namen mit Namensraum aus (`mrpt::obs::CObservation2DRangeScan`).
   Korrigiert wurde die Erwartung im Prüfskript, nicht die Daten.
2. **`rawlog-edit --info` zeigt als frühesten Zeitstempel 0,024916 s statt 0,0 s.** Ursache (Quellcode
   `rawlog-edit_info.cpp`): `firstTimestamp == 0` dient als „nicht gesetzt“, ein Zeitstempel von exakt 0,0 wird daher
   übergangen. Reine Anzeige-Eigenheit.
3. **Ist der erste Zeitstempel gültig?** `Clock::toDouble()` liefert für ungültige Zeitstempel ebenfalls 0,0, die Exporte
   sind also mehrdeutig. Laut `libs/core/src/Clock.cpp` zählt MRPT ab 1601 (100-ns-Ticks): `fromDouble(0.0)` ergibt
   116444736·10⁹ Ticks, ein ungültiger Zeitstempel 0 Ticks. **Der erste Scan hat einen gültigen Zeitstempel**
   (1970-01-01 00:00:00 UTC).
4. **Aktions-Zeitstempel:** `_ODO_times.txt` enthält nur 0,0. Der Import setzt für die Odometrie-Aktionen keinen
   Zeitstempel; `icp-slam` nutzt im Actions/SF-Format nur die Pose-Inkremente. Für die Auswertung erfolgt die
   Zuordnung über die Scan-Reihenfolge und `_index.csv`.
   **Korrektur 27.11.2026:** Die Annahme „nutzt nur die Pose-Inkremente“ war falsch. `icp-slam` wandelt jede Aktion in
   eine `CObservationOdometry` mit dem Zeitstempel der Aktion um und bricht bei ungültigem Zeitstempel ab (Abschnitt 9.8).

### 6.5 Empfehlung für den 200-Scan-Test

* Gleicher Weg (`carmen_export.py --count 200`), Scans 1–200 (≈ 5,0 s). In diesem Block liegen **Scan 120 ohne GT**
  und der **doppelte Odometrie-Schritt bei ≈ 4,52 s**; beide werden in der Auswertung ausgewiesen.
* Optional: relative Zeit mit +1,0 s Versatz schreiben, damit kein Zeitstempel exakt 0,0 ist (vermeidet die
  Anzeige-Mehrdeutigkeit aus 6.4/2–3). Funktional nicht nötig; nur mit Zustimmung.

## 8. Checkpoint 09.10.2026 und nächster Arbeitsschritt

### 8.1 Stand

| Schritt | Status |
|---|---|
| MRPT 2.14.12 installiert und geprüft | erledigt (Abschnitt 0) |
| 20-Scan-Rawlog validiert | erledigt, 18/18 (Abschnitt 6) |
| 200-Scan-CARMEN-Datei | **erzeugt**: `results/rawlog/corridor1-3_test200/corridor1-3_test200.carmen.log` (770 922 B, SHA-256 `50f6f66ec3e9e001…`, vollständig in `_meta.json`), Scans 1–200, t0 = 1560200074237828751 ns, Dauer 4,970 s, gleiche Parameter wie der 20-Scan-Test, **ohne** Zeitversatz |
| 200-Scan-Import in RawLogViewer | am 09.10. ausstehend; **erledigt am 27.11.2026** (Abschnitt 9.8) |
| Validierung 200 Scans | am 09.10. ausstehend; **erledigt am 27.11.2026**, 19/19 (Abschnitt 9.8) |
| erster ICP-SLAM-Lauf | am 09.10. noch nicht durchgeführt; **erledigt am 27.11.2026** (Abschnitte 10 und 11) |

Bekannte Auffälligkeiten im 200-Scan-Block (für die Auswertung auszuweisen):
* **Scan 120 ohne Ground Truth** (eine der 5 fehlenden GT-Posen der Sequenz).
* **Odometrie-Schritt bei Scan 182→183** (t_rel 4,520–4,545 s): 0,063 m statt Median 0,0315 m pro Scan (2,0-fach) –
  der bekannte „doppelte Odometrie-Schritt“ (data_preparation.md, Abschnitt 6.3/Pose-Plausibilität).
* Keine GT-Sprünge im Block (der erste liegt bei ≈ 39,5 s).

### 8.2 Nächster Arbeitsschritt

1. **Import (manuell, RawLogViewer):** File → Import → „a CARMEN log…“ →
   `results/rawlog/corridor1-3_test200/corridor1-3_test200.carmen.log`; Dialog „Maximum valid laser range“ = **60**;
   File → Save as… `corridor1-3_test200.rawlog` (gleicher Ordner); File → Open… diese Datei;
   Tools → „Generate odometry and laser text files…“ → gleicher Ordner.
2. **Validierung:** `.\.venv\Scripts\python.exe src\validate_rawlog.py --name corridor1-3_test200`.
   Schlägt eine wesentliche Prüfung fehl: stoppen und analysieren, keine Werte anpassen.
3. **Erster ICP-SLAM-Lauf** (erst nach bestandener Validierung):
   * `config/icp_slam/`: unveränderte Kopie der offiziellen `icp-slam_demo_classic.ini` (Dokumentation) und eine
     Arbeitskopie, in der **nur** `rawlog_file` und `logOutput_dir` geändert sind.
   * Ausgabe nach `results/icp_slam/test200_classic/` (nicht überschreiben); Konsolenausgabe, Exit-Code, Laufzeit
     und Parameter protokollieren.
   * Besonderheiten aus dem Quellcode `libs/apps/src/ICP_SLAM_App.cpp` (2.14.12):
     - Ein Schritt = ein Action/SensoryFrame-Paar = ein Scan → Schritt k ↔ Zeile k in `_index.csv`.
     - Ausgaben: `log_estimated_path.txt` (Schritt, x, y, yaw), `log_odometry_path.txt`, `log_times.txt`
       (ms pro Schritt, Kartengröße), `log_MemoryUsage.txt`, `_finalmap_.simplemap`, `_finalmaps_.txt*` (Punktkarte).
     - Die Demo-Konfiguration erzeugt eine **Punktkarte** (`pointsMap_count=1`, `occupancyGrid_count=0`).
     - `SHOW_PROGRESS_3D_REAL_TIME=1` öffnet ein 3D-Fenster; am Ende wartet `icp-slam` auf einen Tastendruck im
       Fenster (`win3D->waitForKey()`), **nachdem** alle Ergebnisdateien geschrieben sind. Der Prozess wird erst nach
       Vorliegen der Dateien beendet; dies wird protokolliert.
     - Standardeingabe leer übergeben (bei Fehlern „Press any key“).
4. **Auswertung:** geschätzte Laserposen gegen `/gt` unter beiden Frame-Annahmen (`laser`: /gt direkt;
   `base_link`: /gt ⊕ T_base_laser), SE(2)-Ausrichtung, APE/RPE, Radodometrie als Vergleich, Scan 120 ausgeschlossen,
   Laufzeit, Punktkarte, Bericht.

## 7. Stand der Entscheidungen

1. ~~Installation durch den Nutzer~~ – erledigt und geprüft (Abschnitt 0).
2. ~~RawLogViewer-Weg als primärer Konvertierungsweg~~ – umgesetzt und mit 20 Scans validiert (Abschnitt 6).
3. GT-Frame-Interpretation (`laser`) in der Gruppe abstimmen (siehe `data_preparation.md` 6.2) – **offen**.
4. ~~Freigabe des 200-Scan-ICP-SLAM-Tests~~ – freigegeben am 27.11.2026 mit den Konfigurationen A und B (Abschnitt 9).
   Der +1-s-Zeitversatz (Abschnitt 6.5) wird **nicht** übernommen: Die validierte Datenaufbereitung bleibt unverändert.
5. Gemeinsames Koordinatensystem, Austauschformate und Bewertungsmetriken für den Gruppenvergleich – **offen**,
   wird vor der endgültigen Auswertung mit der Gruppe abgestimmt (Vorschlag in Abschnitt 9.7).

## 9. Entscheidungen vom 27.11.2026: Occupancy Grid, Konfigurationen A und B

### 9.1 Anlass

Rückmeldung des Lektors (Simon Schwaiger, über Stefan an die Gruppe):

* Ubuntu/ROS ist **nicht verpflichtend**. Der Ansatz mit Windows 11, Python und MRPT ohne ROS bleibt.
* Die Ergebnisse der SLAM-Verfahren der Gruppe müssen **vergleichbar** sein. Die LiDAR-Verfahren liefern
  2D-Occupancy-Grids. Für Visual SLAM wird eine horizontale Schicht (z. B. 10 cm) aus der 3D-Punktwolke in die Ebene
  projiziert und als Grid gerastert (z. B. 5 × 5 cm).

Die Konfiguration `icp-slam_demo_classic.ini` erzeugt nur eine Punktkarte. Deshalb gibt es zusätzlich Konfiguration B.

### 9.2 Befunde aus dem Quellcode (MRPT 2.14.12)

| Frage | Befund | Quelle |
|---|---|---|
| Kann `icp-slam` ein Grid erzeugen? | Ja. Die Karte ist eine `CMultiMetricMap`; `occupancyGrid_count=1` legt eine `COccupancyGridMap2D` an. Am Ende werden alle Karten mit `saveMetricMapRepresentationToFile("_finalmaps_.txt")` gespeichert. | `libs/apps/src/ICP_SLAM_App.cpp`, `libs/maps/src/maps/CMultiMetricMap.cpp` |
| Dateinamen | `_finalmaps_.txt_<Klasse>_<NN>` (`<Klasse>` mit bereinigtem Namensraum, z. B. `mrpt__maps__CSimplePointsMap` – am 27.11.2026 beobachtet, siehe 10.5): Punktkarte → `….txt` (`%f %f %f`, x y z); Grid → `….png` + `…_limits.txt` (`[x_min x_max y_min y_max]`) | `CPointsMap.h`, `COccupancyGridMap2D_io.cpp` |
| PNG-Ausrichtung | `getAsImage(img)` mit `verticalFlip=false` schreibt Gridzeile y in Bildzeile `size_y−1−y`: **normale Kartenausrichtung** (+y nach oben, erste Bildzeile = `y_max`). Grauwert = 255 · p, p = 1 frei, 0 belegt, 0,5 unbeobachtet. *(In der Analyse vom 27.11. zunächst falsch als „gespiegelt“ angegeben; korrigiert.)* | `COccupancyGridMap2D_getAs.cpp` |
| Auflösung | `resolution` in `[…_occupancyGrid_00_creationOpts]`; Grenzen werden auf Vielfache der Auflösung gerundet; das Grid wächst bei Bedarf automatisch. | `COccupancyGridMap2D_common.cpp` |
| Punktkarte und Grid zugleich | Ja. Mit `matchAgainstTheGrid=0` richtet ICP gegen die **Punktkarte** aus; das Grid wird nur zusätzlich befüllt. Mit `true` wird gegen das Grid ausgerichtet (anderer Algorithmus). | `libs/slam/src/slam/CMetricMapBuilderICP.cpp` (Auswahl `matchWith`) |
| Ungültige Strahlen | Standard `considerInvalidRangesAsFreeSpace=true`: Für ungültige Strahlen wird Freiraum bis `min(maxDistanceInsertion, 0,5 · letzter gültiger Messwert)` eingetragen. Betrifft die 7 % `+inf`-Strahlen und den zusätzlichen 721. Strahl (+90°), der in **jedem** Scan ungültig ist. | `COccupancyGridMap2D_insert.cpp` |
| `maxDistanceInsertion` | Gültige Strahlen tragen Freiraum bis `min(r, maxDistanceInsertion)` ein; eine belegte Zelle nur, wenn `r < maxDistanceInsertion`. Standard 15 m. | `COccupancyGridMap2D_insert.cpp` |
| Ausgabeordner | `icp-slam` **löscht beim Start alle Dateien in `logOutput_dir`** (`deleteFilesInDirectory(OUT_DIR)`). | `ICP_SLAM_App.cpp` |

### 9.3 Entscheidungen

1. Konfiguration **A** ist die unveränderte Baseline (offizielle `icp-slam_demo_classic.ini`); nur die Dateipfade sind angepasst.
2. Konfiguration **B** = A + 2D-Occupancy-Grid, freigegeben.
3. Rasterauflösung **0,05 m**.
4. `considerInvalidRangesAsFreeSpace=0`: Ungültige Strahlen erzeugen keinen künstlichen Freiraum.
5. `maxDistanceInsertion=30` für den Test (Auswirkungen in 9.5).
6. `matchAgainstTheGrid=0` bleibt: ICP arbeitet weiter gegen die Punktkarte.
7. Anhand der Ergebnisse wird geprüft, ob die Trajektorien von A und B übereinstimmen.
8. Variante C (offizielle `icp-slam_demo_classic_gridmatch.ini`, ICP gegen das Grid) erst in der Parameterstudie.

Reihenfolge: 200-Scan-Datensatz vollständig validieren → Lauf A → Lauf B → Vergleich. Die validierte Datenaufbereitung,
Originaldaten und vorhandene Ergebnisse werden nicht verändert bzw. überschrieben. Keine Commits/Pushes ohne Freigabe.

### 9.4 Konfigurationsdateien (`config/icp_slam/`)

| Datei | Inhalt | SHA-256 |
|---|---|---|
| `icp-slam_demo_classic.official.ini` | byte-identische Kopie von `tools/MRPT/share/mrpt/config_files/icp-slam/icp-slam_demo_classic.ini` (Referenz, nicht verwendet) | `c1da00fc9dedcd74f1bd385dec13b3a9889d6f4c90be531826706e606b15e986` |
| `test200_A_classic.ini` | Konfiguration A | `1f97fcff903bb6ec3d7e609409519c6dbaf4d3981e7a4730b9c1ed0755a91a2b` |
| `test200_B_classic_grid.ini` | Konfiguration B | `03a4bf5b32f6d09acf988f7cf533f0e468d3494d33abca1a5a2f60a6d5d037c8` |

Pfade in den Dateien sind relativ zum Projektordner (Arbeitsverzeichnis von `icp-slam`).

**Offiziell → A** (einzige Änderungen):

| Schlüssel `[MappingApplication]` | offiziell | A |
|---|---|---|
| `rawlog_file` | `../../datasets/2006-01ENE-21-SENA_Telecom Faculty_one_loop_only.rawlog` | `results/rawlog/corridor1-3_test200/corridor1-3_test200.rawlog` |
| `logOutput_dir` | `LOG_ICP-SLAM` | `results/icp_slam/test200_A_classic` |

**A → B** (einzige Änderungen):

| Schlüssel | A | B | Wirkung |
|---|---|---|---|
| `[MappingApplication] logOutput_dir` | `results/icp_slam/test200_A_classic` | `results/icp_slam/test200_B_classic_grid` | eigener Ergebnisordner |
| `[MappingApplication] occupancyGrid_count` | `0` | `1` | zusätzliche `COccupancyGridMap2D` |
| `[…_occupancyGrid_00_creationOpts] resolution` | – | `0.05` | Zellgröße 5 cm |
| `[…_creationOpts] min_x/max_x/min_y/max_y` | – | `−10/10/−10/10` | Startgröße im MRPT-Kartenframe; wächst automatisch |
| `[…_insertOpts] maxDistanceInsertion` | – | `30` | siehe 9.5 |
| `[…_insertOpts] maxOccupancyUpdateCertainty` | – | `0.54` | wie offizielle Gridmatch-Konfiguration (MRPT-Standard 0,65) |
| `[…_insertOpts] considerInvalidRangesAsFreeSpace` | – | `0` | kein Freiraum aus ungültigen Strahlen (MRPT-Standard 1) |

Unverändert in A und B: alle `[ICP]`-Parameter, `matchAgainstTheGrid = 0`, `pointsMap_count=1` mit
`minDistBetweenLaserPoints = 0.05`, Lokalisierungs-/Einfügeschwellen (0,2 m/5°, 1,2 m/45°), `minICPgoodnessToAccept = 0.40`,
Visualisierung (`SHOW_PROGRESS_3D_REAL_TIME=1`). Die Unterschiede werden durch `tests/test_icp_slam_io.py` abgesichert.

**Erwartung:** Da ICP in beiden Konfigurationen gegen dieselbe Punktkarte ausrichtet und das Grid darauf keinen Einfluss
hat, müssen geschätzte Trajektorie, Odometriepfad und Punktkarte von A und B **identisch** sein. Nur Laufzeit und
Speicher unterscheiden sich (Grid-Einfügung). Abweichungen wären ein Befund und werden analysiert, nicht korrigiert.

### 9.5 `maxDistanceInsertion = 30`: Auswirkungen

* Betrifft **nur das Grid**, nicht ICP und nicht die Punktkarte. Die Trajektorie hängt nicht davon ab.
* Strahlen mit r ≥ 30 m tragen Freiraum nur bis 30 m ein und erzeugen **keine** belegte Zelle (9.2).
* Anteil gültiger Strahlen über der Grenze (aus `results/data`, nur gelesen):

| Bereich | gültige Strahlen | max. Distanz | > 15 m (MRPT-Standard) | > 30 m | Scans mit Strahl > 30 m |
|---|---|---|---|---|---|
| Test 200 (Scans 1–200) | 101 842 | 19,98 m | 2,23 % | **0 %** | 0 % |
| ganze Sequenz | 1 876 566 | 38,70 m | 1,44 % | 0,37 % | 21,98 % |

→ Im 200-Scan-Test hat 30 m **keine** Wirkung gegenüber „unbegrenzt“; der MRPT-Standard 15 m würde dort 2,2 % der Strahlen
kürzen. In der ganzen Sequenz fehlen im Grid die Endpunkte von 0,37 % der Strahlen (ferne Wände > 30 m); die Punktkarte
enthält sie. Für die ganze Sequenz wird der Wert vor dem Lauf erneut bestätigt.

### 9.6 Werkzeuge (neu; bestehende Skripte unverändert)

| Datei | Zweck |
|---|---|
| `src/icp_slam_io.py` | Lesen von MRPT-INI, `log_*.txt`, Kartendateien; Grid-PNG + Limits (Ausrichtung nach 9.2) |
| `src/run_icp_slam.py` | Startet `icp-slam` für eine Konfiguration. Bricht ab, wenn der Ausgabeordner existiert (Löschverhalten, 9.2), das Rawlog fehlt oder kein bestandener Validierungsbericht mit passender SHA-256 vorliegt. Leere Standardeingabe; ~~beendet den Prozess erst, wenn alle laut Konfiguration erwarteten Kartendateien geschrieben und 5 s größenstabil sind~~ **(korrigiert, 10.5: schließt stattdessen das 3D-Fenster, damit MRPT die gepufferten Protokolle schreibt)**; stoppt bei „Press any key“. Schreibt `run_console.txt` und `run_meta.json` (Konfig-/Rawlog-/Programm-SHA-256, Laufzeit, Endgrund, Dateiliste mit SHA-256, Git-Stand). |
| `src/compare_icp_runs.py` | Vergleich A/B: Laufstatus, gleiche Eingaben, Konfigurationsdiff = freigegebener Diff, B-Werte, Trajektorie und Odometrie byte-identisch + numerische Maximalabweichung, Punktkarten identisch, Grid in B mit 0,05 m, kein Grid in A, Zeit/Speicher je Schritt (beschreibend). Schreibt `comparison.{json,md,png}`; überschreibt nichts. |
| `tests/test_icp_slam_io.py` | 9 Tests: INI-Leser, Konfigurationsdiffs offiziell→A→B, B-Werte, Grid-Ausrichtung mit synthetischem PNG. Stand 27.11.2026: 9/9 bestanden. |

Versionierung (`.gitignore`): Unter `results/icp_slam/` sind Trajektorien, Karten, Konsolenausgaben und Abbildungen
abgeleitete Daten (CC BY-ND) und bleiben lokal; versioniert werden nur `run_meta.json`, `comparison.json`, `comparison.md`.

### 9.7 Ablauf (nächste Schritte)

1. **Import (manuell, RawLogViewer)** wie in 8.2/1: `corridor1-3_test200.carmen.log`, max. Reichweite **60**,
   speichern als `corridor1-3_test200.rawlog`, Datei neu öffnen, „Generate odometry and laser text files…“ in denselben Ordner.
2. **Validierung:** `.\.venv\Scripts\python.exe src\validate_rawlog.py --name corridor1-3_test200` – alle Prüfungen müssen bestehen.
3. **Lauf A:** `.\.venv\Scripts\python.exe src\run_icp_slam.py --config config/icp_slam/test200_A_classic.ini`
4. **Lauf B:** `.\.venv\Scripts\python.exe src\run_icp_slam.py --config config/icp_slam/test200_B_classic_grid.ini`
5. **Vergleich:** `.\.venv\Scripts\python.exe src\compare_icp_runs.py --a results/icp_slam/test200_A_classic --b results/icp_slam/test200_B_classic_grid --out results/icp_slam/compare_test200_A_vs_B`
6. Ergebnisse hier dokumentieren (9.8), danach Entscheidung über die ganze Sequenz.

**Zur Gruppenabstimmung vor der endgültigen Auswertung (Vorschlag, noch nicht beschlossen):** gemeinsamer Bezugsrahmen
`gt_map` (Ausrichtung jeder Trajektorie per Umeyama ohne Skalierung, dieselbe Transformation auf die Karte), Body-Frame
der Trajektorien (`laser`), Visual-Schicht auf Laserhöhe (≈ `base_link` + 0,998 m; Scanebene ≈ 2,3° geneigt),
gemeinsames Rasterskript mit festen Grenzen und Zellkanten auf Vielfachen von 0,05 m, binärer Vergleich belegter Zellen,
Austausch als PGM/YAML (Karte) und TUM (Trajektorie), Metriken APE/RPE sowie Precision/Recall/F1 belegter Zellen mit
Toleranz; Hinweis, dass die GT laserbasiert ist. Eine gemeinsame Auflösung allein garantiert keine Vergleichbarkeit.

### 9.8 Ergebnisse

**Mit dem CARMEN-Rawlog entstanden keine SLAM-Ergebnisse** (Ergebnisse mit dem eigenen Rawlog-Writer: Abschnitte 10
und 11). Ablauf und Befunde:

1. **Import (Nutzer, RawLogViewer):** `corridor1-3_test200.rawlog`, 266 640 B,
   SHA-256 `1ecc93be7581106edd70594b6c01c85737b6b30830f0b594878c86d6cc41847b`; RawLogViewer meldet 400 Einträge,
   200 Scans, 200 Odometrie-Einträge, 6,37 m Odometrieweg, 4,97 s.
2. **Validierung, 1. Durchlauf: 17/18 bestanden.** `odometry_integrated_path_match`: 1,29·10⁻⁵ m bei fester Toleranz
   1·10⁻⁵ m (6,37 m Weg). Analyse (nur lesend): Alle 600 exportierten Inkremente sind gleich den erwarteten Inkrementen,
   gerundet auf 6 Nachkommastellen (`%f`); schon die gerundeten Sollwerte aufsummiert ergeben 1,25·10⁻⁵ m. Die
   CARMEN-Werte (9 Nachkommastellen, Grundlage des Rawlogs) ergeben 1,6·10⁻⁹ m. Ursache ist also allein die
   Rundung des Textexports, deren Fehler mit der Weglänge wächst; die feste Toleranz war nur für den 20-Scan-Test
   (0,61 m, 2,6·10⁻⁶ m) ausreichend. Bericht archiviert in `results/rawlog/corridor1-3_test200/archive_2026-11-27_validation_failed/`.
3. **Prüfung präzisiert (Freigabe des Nutzers):** `src/validate_rawlog.py` prüft den aufsummierten Export jetzt gegen
   die auf 6 Stellen gerundeten Sollinkremente (Toleranz unverändert 1·10⁻⁵ m) und zusätzlich den Abstand zum exakten
   Pfad gegen die Worst-Case-Rundungsschranke `n·5·10⁻⁷·√2 + 5·10⁻⁷·Σ(Restweg)`.
   **2. Durchlauf: 19/19 bestanden** (1,0·10⁻⁶ m gegen gerundet; 1,29·10⁻⁵ m gegen exakt bei Schranke 4,6·10⁻⁴ m).
   Der 20-Scan-Bericht wurde nicht neu erzeugt (Werte erfüllen die neuen Kriterien: 0 Abweichung bzw. 2,6·10⁻⁶ m).
4. **Lauf A, Versuch 1: Abbruch vor dem ersten Scan.** `create_directory: Das System kann den angegebenen Pfad nicht
   finden` – `icp-slam` legt nur die letzte Ordnerebene an, `results/icp_slam/` fehlte. Fehler im Startskript;
   behoben (legt jetzt den übergeordneten Ordner an). Archiviert: `results/icp_slam/_failed_attempts/2026-11-27_test200_A_classic_create_directory/`.
5. **Lauf A, Versuch 2: Abbruch beim ersten Schritt, 0 Scans verarbeitet.**
   `Assert condition failed: odo->timestamp != INVALID_TIMESTAMP` (`CMetricMapBuilderICP.cpp:145`).
   Ursache (Quellcode 2.14.12): `processActionObservation` erzeugt aus jeder `CActionRobotMovement2D` eine
   `CObservationOdometry` mit `obs->timestamp = movEstimation->timestamp`; der RawLogViewer-CARMEN-Import setzt diesen
   Zeitstempel nicht (vgl. 6.4/4). Das per CARMEN-Import erzeugte Rawlog ist damit für `icp-slam` 2.14.12 **nicht
   verwendbar** – unabhängig von Konfiguration A oder B. Archiviert: `…/_failed_attempts/2026-11-27_test200_A_classic_invalid_action_timestamp/`.
6. **Geprüfte offizielle Auswege:**
   * `rawlog-edit --remap-timestamps` ändert nur Beobachtungen, keine Aktionen (`rawlog-edit_remap_timestamps.cpp`).
   * `rawlog-edit` 2.14.12 hat keine Umwandlung in das Observations-only-Format.
   * RawLogViewer „Convert to observations-only rawlog…“ (`main_convert_ops.cpp`, `OnMenuConvertObservationOnly`):
     ersetzt einen fehlenden Aktions-Zeitstempel durch den Zeitstempel der **vorherigen** Beobachtung → Odometrie von
     Scan k erhielte die Zeit von Scan k−1 (25 ms Versatz), die erste Odometrie bliebe ungültig (gleicher Abbruch).
     **Nicht geeignet.**
7. Lauf B und der Vergleich A/B wurden nicht gestartet. → Entscheidung des Nutzers (27.11.2026): eigener
   Python-Rawlog-Writer im Observations-only-Format. Umsetzung, Validierung und Ergebnisse: **Abschnitt 10**.
   Die Konfigurationen `test200_A_classic.ini`/`test200_B_classic_grid.ini` (für das CARMEN-Rawlog) bleiben
   unverändert als Nachweis erhalten; mit ihnen wurde kein Ergebnis erzeugt.

## 10. Observations-only-Rawlog mit eigenem Writer (27.11.2026)

### 10.1 Bisheriger Fehler (Kurzfassung von 9.8)

Das über den RawLogViewer-CARMEN-Import erzeugte Rawlog (Actions/SF-Format) ist korrekt validiert (19/19), aber für
`icp-slam` 2.14.12 **nicht verwendbar**: Der Import setzt keine Zeitstempel für die Odometrie-Aktionen, und
`CMetricMapBuilderICP::processActionObservation` übernimmt genau diesen Zeitstempel in eine `CObservationOdometry`,
die mit `ASSERT_(odo->timestamp != INVALID_TIMESTAMP)` geprüft wird. Kein offizielles Werkzeug behebt das
(`rawlog-edit --remap-timestamps` ändert nur Beobachtungen; RawLogViewer „Convert to observations-only“ setzt den
Zeitstempel des *vorherigen* Scans und lässt die erste Odometrie ungültig).

### 10.2 Prüfung: offizielle Serialisierung ohne Installation?

| Möglichkeit | Ergebnis |
|---|---|
| Python-Bindings (`pymrpt`) im Windows-Build | nicht enthalten – nur 9 Dokumentationsseiten `doc/source/pymrpt_example_*.rst`; kein `.pyd` |
| `mrpt`/`pymrpt` im Projekt- oder System-Python | nicht installiert (Installation nicht freigegeben) |
| Programme in `tools/MRPT/bin` (32) | keines schreibt Scans/Odometrie aus Text- oder Python-Daten: `carmen2rawlog` fehlt, `gps2rawlog` nur GPS, `rawlog-grabber` nur Sensoren, `rawlog-edit` ohne Import |

→ Eigener Writer (Rückfallebene aus Abschnitt 4), Binärformat aus dem Quellcode 2.14.12.

### 10.3 Format und Inhalt

**Binärformat** (`src/mrpt_rawlog_format.py`): `CArchive::WriteObject` = 1 Byte (Namenslänge | 0x80), Klassenname
mit Namensraum, 1 Byte Version, Daten, Endmarke `0x88`; Zeitstempel `uint64` in 100-ns-Ticks seit 1601;
`CObservation2DRangeScan` v7, `CObservationOdometry` v2, eingebettet `CPose3D` v3 und `CPose2D` v1; Datei gzip
(mtime 0, reproduzierbare SHA-256). **Vor der Implementierung an echten MRPT-Bytes überprüft** (vom RawLogViewer
geschriebenes `corridor1-3_test20.rawlog`): Klassennamen, Versionen, Feldfolge, Endmarken und eingebettete Posen
stimmen mit dem Quellcode überein.

**Absolut oder relativ?** MRPT erwartet im Observations-only-Format **absolute Odometrieposen**
(`CRobot2DPoseEstimator::processUpdateNewOdometry(newGlobalOdometry, …)`; Schätzung = letzte Lokalisierung ⊕
(aktuelle Odometrie ⊖ Odometrie bei der letzten Lokalisierung)). Ohne Geschwindigkeiten (`hasVelocities=false`)
extrapoliert MRPT bewusst nicht. Bestätigt durch den Funktionstest (10.5).

**Inhalt** (`src/rawlog_obs_writer.py`; keine erzeugten Messwerte, Datengrundlage wie `carmen_export.py`):

| Element | Umsetzung |
|---|---|
| Scanauswahl | wie CARMEN-Export: ab erstem Scan in der Odometrie-Zeitspanne (Scan 1), keine Extrapolation |
| Reihenfolge | je Scan `CObservationOdometry`, dann `CObservation2DRangeScan`, beide mit dem **Original-Zeitstempel des Scans** |
| Zeitstempel | Bag-Header-Stempel, `ns // 100 + 116444736000000000` (Abschneiden auf 100 ns: max. 51 ns Abweichung im Block) |
| Odometrie | absolute Pose im **Laser-Frame**, identisch zum validierten CARMEN-Export (/odom 20 Hz SE(2)-interpoliert auf den Scanzeitpunkt ⊕ T_base_laser); Label `ODOMETRY`; ohne Encoder/Geschwindigkeiten |
| Laser | die **720 Originalstrahlen** (float32), `aperture` = 0,25° · 719, `rightToLeft` = true, `maxRange` = 60 m, Label `LASER` |
| Sensorpose | reine Drehung um (angle_min + angle_max)/2 = **−0,125°**, Translation 0: MRPT-Fächer ist symmetrisch um 0, der Originalfächer reicht von −90° bis +89,75°. Damit liegt jeder Strahl auf seinem Originalwinkel (max. 5,1·10⁻⁸ rad). **Kein zusätzlicher Strahl** mehr (anders als beim CARMEN-Weg) |
| Ungültige Strahlen | Gültigkeit 0, Zahlenwert = `maxRange` (wie CARMEN-Import; von MRPT wegen Gültigkeit 0 nicht ausgewertet) |

Neue Dateien je Rawlog (`results/rawlog/<name>/`): `<name>.rawlog`, `<name>_index.csv` (Scan ↔ MRPT-Schritt ↔ Zeit ↔
Odometrie; Schritt 2k = Odometrie, 2k+1 = Scan k), `<name>_meta.json`.

### 10.4 Validierung (`src/validate_obs_rawlog.py`)

Drei unabhängige Ebenen: **A** exaktes Zurücklesen der Binärdatei gegen Soll-Werte aus `results/data`;
**B** Kalibrierung des Lesers an der von MRPT geschriebenen CARMEN-Datei + Abgleich mit der validierten
CARMEN-Referenz; **C** offizielle Werkzeuge `rawlog-edit --info`, `--list-timestamps`, `--export-txt` (Toleranzen aus
deren Ausgabeformat: Zeit 6 Nachkommastellen → 1·10⁻⁶ s, Entfernungen `%.03f` → 5·10⁻⁴ m, Odometrie `%18.5f` → 5·10⁻⁶).

| Rawlog | Scans / Beobachtungen | Größe | SHA-256 | Ergebnis |
|---|---|---|---|---|
| `corridor1-3_obs20` (Referenz `corridor1-3_test20`) | 20 / 40 | 26 717 B | `a13f97870ff604a39e44284b72c7eeb95f2a0db4c7c528118ab4a977047b990e` | **36/36** (2. Durchlauf) |
| `corridor1-3_obs200` (Referenz `corridor1-3_test200`) | 200 / 400 | 239 059 B | `69a04928194a3deadf83ff9fc4436b15aedda84c656c226e56738fba9b049a0a` | **36/36** |

Kernergebnisse (200 Scans): Entfernungen der 101 842 gültigen Strahlen **bitgleich**, Gültigkeitsmasken ohne
Abweichung, Strahlwinkel max. 5,1·10⁻⁸ rad, Zeitstempel max. 51 ns vom Bag-Stempel, Odometrie **identisch** (0,0) zur
CARMEN-Referenz, Leser dekodiert die 200 von MRPT geschriebenen Scans exakt; `rawlog-edit`: 400 Objekte,
Observations-Format „Yes“, Labels `LASER, ODOMETRY`, Textexporte innerhalb der Ausgabegenauigkeit.
Hinweis: Die Zeitabweichung der Textausgaben erreichte 9,5·10⁻⁷ s bei 1·10⁻⁶ s Toleranz (6 Nachkommastellen +
double-Auflösung bei 1,56·10⁹ s); die Toleranz wurde **nicht** verändert, ist für die ganze Sequenz aber zu beobachten.

**Befunde während der 20-Scan-Validierung (1. Durchlauf 28/31, archiviert unter
`results/rawlog/corridor1-3_obs20/archive_2026-11-27_validation_failed/`):**
1. `A_odometrie_wie_index` 7,1·10⁻¹⁵: Der Standard-CSV-Parser von pandas liest Gleitkommazahlen nicht bitgenau
   zurück (gemessen: Standard vs. `float_precision="round_trip"` = 7,1·10⁻¹⁵). Der Validator parst jetzt exakt;
   die Prüfung selbst bleibt „exakt gleich“.
2. `C_export_*`: **Fehler in MRPT 2.14.12** – `rawlog-edit --export-txt` bildet das Ausgabepräfix aus
   `extractFileDirectory(in) + extractFileName(in)`; `extractFileDirectory` liefert über `fs::path::parent_path()`
   den Ordner **ohne** Trennzeichen (`libs/system/src/filesystem.cpp`). Die Dateien landeten als
   `results\rawlog\corridor1-3_obs20corridor1-3_obs20_LASER.txt`. Ausweg: Aufruf im Ordner des Rawlogs mit bloßem
   Dateinamen. Die falsch abgelegten Dateien sind im Archivordner aufbewahrt.

### 10.5 ICP-SLAM-Funktionstest (20 Scans, `config/icp_slam/obs20_A_classic.ini`)

**Versuch 1 (archiviert: `results/icp_slam/_failed_attempts/2026-11-27_obs20_A_classic_timeout_protokolle_nicht_geschrieben/`):**
Die Verarbeitung lief vollständig (40 Schritte, „**END**“, Karten gespeichert), das Startskript beendete den
Prozess aber erst nach 300 s Zeitüberschreitung, und `log_estimated_path.txt`, `log_odometry_path.txt`, `log_times.txt`
waren **leer**. Ursachen (Fehler im Startskript):
* MRPT benennt die Kartendateien mit Namensraum (`_finalmaps_.txt_mrpt__maps__CSimplePointsMap_00.txt`); das
  Suchmuster erkannte sie nicht.
* Die Protokolle sind gepuffert und werden erst geschrieben, wenn `run()` endet – also **nach** `waitForKey()`.
  Ein Beenden von außen verliert sie; das ursprüngliche Vorgehen „Prozess nach dem Schreiben der Karten beenden“
  (Abschnitt 9.6) war daher falsch.

**Lösung:** `waitForKey()` endet auch, wenn das Fenster geschlossen wird (`CBaseGUIWindow.cpp`:
`if (!isOpen()) return 0;`). `run_icp_slam.py` schließt nach dem Schreiben aller erwarteten Kartendateien genau das
Fenster „ICP-SLAM @ MRPT C++ Library“ dieses Prozesses mit `WM_CLOSE` (wie ein Klick auf „X“) und verlangt danach ein
normales Programmende mit Rückgabecode 0. Konfiguration A bleibt unverändert (auch `SHOW_PROGRESS_3D_REAL_TIME=1`).

**Versuch 2: bestanden** (`src/check_icp_run.py`, 8/8): 40 Schritte, Rückgabecode 0; MRPTs eigene aufsummierte
Odometrie (`log_odometry_path.txt`) = erwartete relative Laser-Odometrie (max. 5,0·10⁻⁷, Ausgaberundung) →
**MRPT liest die Werte als absolute Odometrieposen**; Punktkarte 216 Punkte; nur die zwei erwarteten Warnungen beim
ersten Scan („new pose extrapolation failed“ – noch keine Lokalisierung; „Cannot do ICP: empty pointmap“).

**Befund Kartenframe:** Die geschätzte Startpose ist **nicht** (0, 0, 0), sondern die absolute Odometriepose des ersten
Scans (36,698 m; −4,385 m; −1,866 rad). Grund (`CRobot2DPoseEstimator::getLatestRobotPose`): Vor der ersten
Lokalisierung gilt Pose = 0 ⊕ (Odometrie ⊖ 0). **Der MRPT-Kartenframe ist damit der Odometrie-Frame (Laser).** Die erste
Fassung der Prüfung erwartete (0, 0, 0) wie im Actions/SF-Format – eine falsche Erwartung; der Bericht dazu ist als
`pruefung_lauf_v1_falsche_startpose_erwartung.*` erhalten, die Erwartung wurde mit Quellenangabe korrigiert.

### 10.6 Läufe A und B (200 Scans)

| | A `obs200_A_classic.ini` | B `obs200_B_classic_grid.ini` |
|---|---|---|
| Konfiguration | offiziell, nur `rawlog_file`/`logOutput_dir` (SHA-256 `ea8d9853…`) | A + Grid (SHA-256 `3405ade7…`) |
| Ende | Fenster geschlossen, Rückgabecode 0 | Fenster geschlossen, Rückgabecode 0 |
| Schritte | 400 | 400 |
| Prüfung des Laufs (`check_icp_run.py`) | 8/8 | 8/8 |
| MRPT-Odometrie vs. erwartet | 5,0·10⁻⁷ | 5,0·10⁻⁷ |
| Keyframes (Kartengröße am Ende) | 6 | 6 |
| Punktkarte | 1 324 Punkte | 1 324 Punkte (identisch) |
| Abstand ICP-Schätzung ↔ Odometrie (beschreibend, kein GT-Vergleich) | Ende 0,253 m, max. 0,255 m; Gier max. 0,77° auf 6,37 m | identisch |
| Kartenaufbauzeit `log_times.txt` (Summe / Mittel / Max je Schritt) | 27,5 ms / 0,07 ms / 1,69 ms | 28,1 ms / 0,07 ms / 1,25 ms |
| Speicher am Ende | 54,5 MiB | 67,5 MiB |
| Gesamtdauer inkl. 3D-Visualisierung | 136,3 s | 120,8 s |
| Warnungen / Fehler | 2 erwartete Warnungen (erster Scan) / keine | gleich |

**Vergleich A/B (`compare_icp_runs.py`, 11/11 bestanden; Bericht `results/icp_slam/compare_obs200_A_vs_B_v2/`):**
geschätzte Trajektorie, Odometriepfad und Punktkarte **byte-identisch** (alle Differenzen 0,0); Konfigurationsdiff genau
wie freigegeben; A ohne Grid. → Das Grid beeinflusst ICP nicht (Entscheidung 6/7 bestätigt).

**Occupancy Grid (B):** 1 100 × 780 Zellen à **0,05 m** (Auflösung aus PNG und Grenzen nachgerechnet), Grenzen
x −10 … 45 m, y −29 … 10 m im Odometrie-Frame (Startgröße ±10 m, automatisch gewachsen); 979 belegte, 54 874 freie,
802 147 unbeobachtete Zellen. Es enthält nur die **6 Keyframes** (Einfügen erst nach 1,2 m bzw. 45°,
`insertionLinDistance`/`insertionAngDistance` der offiziellen Konfiguration). Die Abbildung zeigt, dass die
Freiraumstrahlen des Grids an den Punkten der Punktkarte enden (Ausrichtung des PNG bestätigt).

**Einordnung der Zeiten:** `log_times.txt` misst nur `processObservation` je Beobachtung; ICP läuft nur nach 0,2 m bzw.
5° Bewegung, eingefügt wird alle 1,2 m. Die Gesamtdauer wird von der 3D-Visualisierung bestimmt und ist kein
Leistungsmaß. Der Mehrbedarf von B zeigt sich im Speicher (+13 MiB für das Grid), kaum in der Rechenzeit.

Hinweis: Der erste Vergleichsbericht `compare_obs200_A_vs_B/` (gleiches Ergebnis, 11/11) wurde mit der englischen
Skriptfassung erzeugt und hat eine falsche Achsenbeschriftung („laser pose of the first scan“); er bleibt unverändert
erhalten, maßgeblich ist `compare_obs200_A_vs_B_v2/`.

### 10.7 Werkzeuge (neu bzw. geändert am 27.11.2026)

| Datei | Zweck / Änderung |
|---|---|
| `src/mrpt_rawlog_format.py` | neu: Schreiben/Lesen des MRPT-Binärformats (4 Klassen), gzip |
| `src/rawlog_obs_writer.py` | neu: Observations-only-Rawlog aus `results/data` |
| `src/validate_obs_rawlog.py` | neu: Validierung A/B/C (10.4) |
| `src/check_icp_run.py` | neu: Prüfung eines einzelnen Laufs (10.5) |
| `src/run_icp_slam.py` | Fenster schließen statt Prozess beenden; Schrittzahl aus dem Validierungsbericht (2 je Scan im Observations-only-Format); deutsch |
| `src/icp_slam_io.py` | Suchmuster für Kartendateien mit Namensraum; deutsch |
| `src/compare_icp_runs.py` | deutsch; Achsenbeschriftung korrigiert |
| `tests/test_mrpt_rawlog_format.py` | neu: 10 Tests (Zeit, Rundreise, Fehlerfälle, Kalibrierung an MRPT-Datei) |
| `tests/test_icp_slam_io.py` | deutsch; prüft auch die obs-Konfigurationen und Dateinamen mit Namensraum |
| `config/icp_slam/obs20_A_classic.ini`, `obs200_A_classic.ini`, `obs200_B_classic_grid.ini` | neu, erzeugt aus der offiziellen Datei (Diffs durch Tests abgesichert) |

Testsuite am 27.11.2026: **37/37 bestanden**. Die CARMEN-Pipeline (`carmen_export.py`, `validate_rawlog.py`, deren
Ergebnisse) ist unverändert als Referenz erhalten. Die älteren, aus Oktober stammenden Skripte haben noch englische
Kommentare; sie wurden nicht angefasst, um die validierte Datenaufbereitung nicht zu verändern.

### 10.8 Offen (Stand vor Abschnitt 11)

* ~~Vollständige Sequenz~~ – freigegeben und durchgeführt, Abschnitt 11.
* Kartenvergleich und Gruppenabstimmung (Abschnitt 9.7) – offen.

## 11. Vollständige Sequenz und Baseline-Auswertung (27.11.2026)

Freigabe des Nutzers: vollständige Sequenz mit dem Observations-only-Writer, Läufe A und B mit unveränderten
Parametern, wissenschaftliche Auswertung. **Vollständiger Ergebnisbericht mit allen Messwerten:
[ergebnisbericht_baseline.md](ergebnisbericht_baseline.md).** Kurzfassung:

* Rawlog `corridor1-3_obs2801`: 2 801 Scans (Scan 0 ohne Odometrie ausgelassen), 5 602 Beobachtungen, **36/36**.
  Zeitprüfung der Textausgaben bestanden; Fehlerbudget exakt hergeleitet (Schranke Text ↔ Binär-Tick 7,19·10⁻⁷ s,
  gemessen 7,00·10⁻⁷ s; `Clock::toDouble` rundet zusätzlich bei `double(Ticks seit 1970)` um bis zu 1 Tick).
* Läufe `obs2801_A_classic` (1 827,9 s) und `obs2801_B_classic_grid` (1 737,1 s): je 5 602 Schritte, Rückgabecode 0,
  `check_icp_run.py` 8/8; Vergleich A/B **11/11, byte-identisch** (13 738 Punkte, 62 Keyframes).
* Warnung „new pose extrapolation failed“ zusätzlich bei Scans ≈2209–2238: Stillstand 51,1–56,1 s, letzte
  Lokalisierung älter als `max_localiz_age` = 4 s; gleichwertiger Rückfall auf letzte Pose ⊕ Odometrie.
* APE-RMSE (GT „laser“): ICP-SLAM 0,337 m (Startpose) / 0,092 m (SE(2)); Radodometrie 1,897 m / 0,223 m.
  RPE-Translation-RMSE Δ = 5 m: ICP 0,066 m, Radodometrie 0,232 m. „laser“ passt besser als „base_link“.
* Grid 1 340 × 1 480 Zellen à 0,05 m; 160 von 41 495 Keyframe-Strahlen (0,39 %) ≥ 30 m, ihre Endpunkte (ferne
  Korridor-Stirnwände) fehlen im Grid.
* Neue Werkzeuge: `src/trajektorien_metriken.py` (+ 7 Tests), `src/auswertung_baseline.py`;
  Konfigurationen `obs2801_A_classic.ini` (SHA-256 `cec0f699…`), `obs2801_B_classic_grid.ini` (`8ccf8cdc…`).
  Testsuite 44/44.

## Quellen

## Quellen

* Windows-Release: https://github.com/MRPT/mrpt/releases/tag/Windows-nightly-builds
* Quellcode 2.14.12: https://github.com/MRPT/mrpt/tree/2.14.12 (`apps/RawLogViewer/main_imports_exports.cpp`,
  `libs/serialization/src/CArchive.cpp`, `libs/obs/src/CObservation2DRangeScan.cpp`, `libs/obs/src/CObservationOdometry.cpp`,
  `libs/poses/src/CPose3D.cpp`, `libs/poses/src/CPose2D.cpp`, `libs/obs/src/carmen_log_tools.cpp`,
  `libs/apps/src/ICP_SLAM_App.cpp`, `libs/slam/src/slam/CMetricMapBuilderICP.cpp`, `libs/maps/src/maps/CMultiMetricMap.cpp`,
  `libs/maps/src/maps/COccupancyGridMap2D_common.cpp`, `…_io.cpp`, `…_getAs.cpp`, `…_insert.cpp`, `libs/maps/include/mrpt/maps/CPointsMap.h`)
* icp-slam: https://docs.mrpt.org/reference/latest/page_app_icp-slam.html
