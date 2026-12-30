# Ergebnisbericht: MRPT-ICP-SLAM-Baseline auf OpenLORIS-Scene corridor1-3

Stand: 27.11.2026 · MRPT 2.14.12 (Windows 11, ohne ROS) · Teilprojekt EAR-LAB (Ali Bagheri)

Alle Zahlen stammen aus den Läufen und Auswertungsdateien dieses Projekts
(`results/icp_slam/obs2801_*`, `results/icp_slam/compare_obs2801_A_vs_B/`, `results/icp_slam/auswertung_obs2801/`).
Methodische Grundlagen und Fehleranalysen: [mrpt_setup.md](mrpt_setup.md), Abschnitte 9–11.

---

## 1. Zusammenfassung

| Kennzahl (GT-Interpretation „laser“, alle 2 796 gültigen GT-Posen) | ICP-SLAM | Radodometrie |
|---|---|---|
| APE-RMSE, Startposen-Ausrichtung | **0,337 m** | 1,897 m |
| APE-RMSE, SE(2)-Ausrichtung ohne Skalierung | **0,092 m** | 0,223 m |
| APE-Max, SE(2) | 0,364 m | 0,445 m |
| Gier-APE-RMSE, SE(2) | 0,38° | 2,51° |
| RPE-Translation-RMSE, Δ = 1 m / 5 m | 0,050 m / **0,066 m** | 0,070 m / 0,232 m |
| RPE-Rotation-RMSE, Δ = 1 m / 5 m | 0,24° / 0,34° | 0,41° / 0,62° |

* ICP-SLAM verringert gegenüber der Radodometrie die akkumulierte Drift (Startposen-Ausrichtung) um den Faktor 5,6
  und den Formfehler (SE(2)) um den Faktor 2,4; der lokale Fehler über 5 m sinkt um den Faktor 3,5.
* Die Läufe A (Punktkarte) und B (Punktkarte + Occupancy Grid) liefern **byte-identische** Trajektorien,
  Odometriepfade und Punktkarten: Das Grid beeinflusst ICP nicht.
* Die GT-Interpretation „laser“ führt für ICP-SLAM zu deutlich kleineren Fehlern als „base_link“
  (APE-SE(2)-RMSE 0,092 m gegenüber 0,163 m; RPE Δ = 5 m 0,066 m gegenüber 0,183 m). Das stützt den Befund der
  Datenprüfung, dass `/gt` den Laser-Frame beschreibt.
* Einschränkung: Die Ground Truth ist laserbasiert (hector_mapping-Variante, Shi et al. 2020) und damit nicht
  unabhängig von den Laserdaten, die auch ICP-SLAM nutzt.

## 2. Daten und Vorgehen

### 2.1 Eingabedaten

| Eigenschaft | Wert |
|---|---|
| Sequenz | OpenLORIS-Scene `corridor1-3`, 2 802 Laserscans (Hokuyo UTM-30LX, 40 Hz, 720 Strahlen, −90° … +89,75°) |
| verarbeitet | **2 801 Scans** (Index 1–2801), 69,95 s |
| ausgelassen | Scan 0: liegt 23,8 ms vor der ersten Odometriemessung; ohne Extrapolation keine Odometrie |
| Odometrie | `/odom` (20 Hz), SE(2)-interpoliert auf die Scanzeitpunkte, ⊕ T_base_laser (Laser-Frame), absolut |
| Rawlog | `corridor1-3_obs2801.rawlog`, Observations-only, 5 602 Beobachtungen, 3 806 163 B, SHA-256 `dd8bc0a012f7156b3789b3ca02600cdcda236b4e57585a6f01f7cb54e1673fa3` |

### 2.2 Validierung des Rawlogs (`validate_obs_rawlog.py`): **36/36 bestanden**

* Entfernungen aller 1 875 983 gültigen Strahlen bitgleich zum Original; Gültigkeitsmasken ohne Abweichung;
  Strahlwinkel max. 5,1·10⁻⁸ rad; alle 720 Originalstrahlen, kein zusätzlicher Strahl.
* Binäre Zeitstempel: exakt gleich `Bag-Stempel // 100 ns` (Abweichung zum Bag-Stempel max. 51 ns durch das
  MRPT-Tickraster von 100 ns); streng monoton; Odometrie und Scan je Paar mit gleichem Zeitstempel.
* Odometrie der ersten 200 Scans identisch (0,0) zur validierten CARMEN-Referenz; Leser an der von MRPT
  geschriebenen Referenzdatei kalibriert.
* `rawlog-edit` 2.14.12: 5 602 Objekte, Observations-Format, Labels `LASER, ODOMETRY`, Textexporte innerhalb ihrer
  Ausgabegenauigkeit.

**Zeitstempelprüfung der Textausgaben:** bestanden (max. 9,5·10⁻⁷ s bei Toleranz 1·10⁻⁶ s). Exakte Nachrechnung mit
Brucharithmetik: Abweichung Textausgabe ↔ binärer Tick max. **7,00·10⁻⁷ s**. Hergeleitete Schranke aus dem Quellcode
(`Clock::toDouble`: `double(Ticks seit 1970) / 1e7`, Ausgabe mit 6 Nachkommastellen):

| Fehlerquelle | max. Beitrag |
|---|---|
| Ausgabe mit 6 Nachkommastellen | 5,0·10⁻⁷ s |
| `double(Ticks seit 1970)` (≈1,56·10¹⁶ > 2⁵³, Abstand 2 Ticks) | 1,0·10⁻⁷ s |
| Division durch 10⁷ (halbe ULP bei 1,56·10⁹ s) | 1,19·10⁻⁷ s |
| **Schranke Text ↔ Binär-Tick** | **7,19·10⁻⁷ s** |

Der Validator vergleicht zusätzlich in double-Arithmetik mit dem Bag-Stempel (Abschneiden < 1·10⁻⁷ s, Umwandlung
int64 → double ≤ 1,28·10⁻⁷ s, Produkt- und Parse-Rundung je ≤ 1,19·10⁻⁷ s); diese Kette kann theoretisch ≈1,18·10⁻⁶ s
erreichen. Die Toleranz wurde **nicht** verändert. Empfehlung (nicht umgesetzt, Freigabe nötig): Textzeiten exakt
(Brucharithmetik) gegen den binären Tick mit der Schranke 7,19·10⁻⁷ s prüfen.

### 2.3 Konfigurationen

| | A `obs2801_A_classic.ini` | B `obs2801_B_classic_grid.ini` |
|---|---|---|
| Grundlage | offizielle `icp-slam_demo_classic.ini`, nur `rawlog_file`/`logOutput_dir` geändert | A + Occupancy Grid |
| Karten | Punktkarte | Punktkarte + Grid (`resolution=0.05`, `maxDistanceInsertion=30`, `considerInvalidRangesAsFreeSpace=0`, `maxOccupancyUpdateCertainty=0.54`) |
| ICP | gegen Punktkarte (`matchAgainstTheGrid = 0`), `icpClassic`, alle `[ICP]`-Werte offiziell | identisch |
| SHA-256 | `cec0f699f441df76f1179e8ebdcaca6450c456ef5bb0ec8077ecb795167dc100` | `8ccf8cdccb71ce3b366cc8673bb7cd4d90bf236ad9bf68b8d7e488a8ab937415` |

Keine Parameteroptimierung (Baseline).

## 3. SLAM-Läufe

| | A | B |
|---|---|---|
| Ende | Fenster geschlossen, Rückgabecode 0 | Fenster geschlossen, Rückgabecode 0 |
| Schritte | 5 602 (= 2 801 × Odometrie + Scan) | 5 602 |
| Prüfung des Laufs (`check_icp_run.py`) | 8/8 | 8/8 |
| MRPT-Odometrie vs. Eingabe (aufsummiert über 71,46 m) | max. 5,0·10⁻⁷ (Ausgaberundung) | gleich |
| Startpose | erste Odometriepose (36,698 m; −4,385 m; −1,866 rad) | gleich |
| Fehler in der Konsole | keine | keine |

**Warnungen (beide Läufe gleich):** „Cannot do ICP: empty pointmap“ (1×, erster Scan) und „new pose extrapolation
failed, using last pose as is“ (4× ausgegeben, MRPT drosselt auf höchstens eine Meldung je 10 s): einmal beim
ersten Scan, dreimal zwischen Schritt 4419 und 4477 (Scans ≈2209–2238). Ursache: Zwischen Scan 2046 und 2246
(t = 51,1–56,1 s) bewegt sich der Roboter kaum (Mittel 0,065 m/s); die ICP-Schwellen 0,2 m / 5° werden 5 s lang nicht
erreicht, die letzte Lokalisierung ist älter als `max_localiz_age` = 4 s. MRPT verwendet dann letzte Pose ⊕
Odometrie – ohne Geschwindigkeiten gleichwertig zur Extrapolation. Kein Einfluss auf die Ergebnisse erkennbar.

**Vergleich A/B (`compare_icp_runs.py`): 11/11 bestanden.** Geschätzte Trajektorie (5 602 Schritte), Odometriepfad
und Punktkarte (13 738 Punkte) byte-identisch; alle Differenzen 0,0; Konfigurationsdiff genau wie freigegeben.

## 4. Karten

### 4.1 2D-Punktkarte (A, identisch in B)

13 738 Punkte aus **62 Keyframes**; Ausdehnung x 21,58 … 51,12 m, y −62,17 … −3,65 m (MRPT-Kartenframe =
Odometrie-Frame). Abbildung: `results/icp_slam/auswertung_obs2801/abb4_punktkarte.png`.

Keyframes werden nach 1,2 m bzw. 45° eingefügt (offizielle Werte). Zwischen Schritt 4063 und 4599
(Scans 2031–2299, t ≈ 50,7–57,4 s; Stillstand 51,1–56,1 s) wurde kein Keyframe eingefügt.

### 4.2 Occupancy Grid (B)

| Eigenschaft | Wert |
|---|---|
| Zellen | 1 340 × 1 480 = 1 983 200, Auflösung **0,05 m** (aus PNG und Grenzen nachgerechnet) |
| Grenzen | x −10 … 57 m, y −64 … 10 m (Odometrie-Frame; Startgröße ±10 m, automatisch gewachsen) |
| belegt (p < 0,5) | 4 432 |
| frei (p > 0,5) | 128 377 |
| unbeobachtet | 1 850 391 |

Abbildung: `results/icp_slam/auswertung_obs2801/abb5_occupancy_grid.png` (Ausrichtung durch Überlagerung mit der
Trajektorie geprüft).

### 4.3 Einfluss der Strahlen ≥ 30 m (`maxDistanceInsertion = 30`)

Im Grid tragen Strahlen mit r ≥ 30 m Freiraum nur bis 30 m ein und erzeugen **keine** belegte Zelle
(`COccupancyGridMap2D_insert.cpp`); die Punktkarte enthält ihre Endpunkte.

| | Wert |
|---|---|
| gültige Strahlen in den 62 Keyframes | 41 495 |
| davon ≥ 30 m | **160 (0,39 %)** in 15 Keyframes; max. 38,56 m |
| betroffene Endpunkt-Zellen (0,05 m) | 122 (alle innerhalb der Gridgrenzen) |
| deren Zustand im Grid | 54 belegt (durch andere, nähere Messungen), **63 frei**, 5 unbeobachtet |
| zum Vergleich alle 2 801 Scans | 6 988 von 1 875 983 gültigen Strahlen ≥ 30 m (0,37 %) |

Die Endpunkte liegen an den beiden fernen Korridor-Stirnwänden (Abbildung 5, orange Kreuze). **Folge:** Diese
Wandabschnitte fehlen im Grid teilweise (68 von 122 Zellen nicht belegt), sind in der Punktkarte aber vorhanden.
Dass 63 dieser Zellen als *frei* gelten, entsteht durch Freiraum anderer Strahlen bzw. kleine Posenfehler zwischen
Keyframes. Für einen Kartenvergleich mit der Gruppe ist zu vereinbaren, ob Endpunkte jenseits 30 m berücksichtigt werden.

## 5. Trajektorienauswertung (`auswertung_baseline.py`, `trajektorien_metriken.py`)

### 5.1 Methode

* **Frames:** Geschätzte Posen sind Laserposen im MRPT-Kartenframe = Odometrie-Frame (nicht der Frame des ersten
  Scans). Je Scan wird der Schritt 2k+1 (nach Verarbeitung des Scans) verwendet. Radodometrie = absolute
  Laser-Odometrie aus dem Rawlog (gleicher Frame). GT in `gt_map`.
* **Zuordnung:** GT-Pose mit exakt gleichem Zeitstempel wie der Scan (keine Interpolation).
* **GT-Interpretationen:** „laser“ (GT = Laserpose; Ergebnis der Datenprüfung) und „base_link“ (wie deklariert;
  Laserpose = GT ⊕ T_base_laser mit (0,1435 m; −0,0964 m; 0,112°)).
* **Ausrichtungen:** Startpose (T = gt₀ ⊕ est₀⁻¹ am ersten gültigen Paar; misst akkumulierte Drift) und SE(2) ohne
  Skalierung (Umeyama/Kabsch über alle gültigen Positionen; misst die Formtreue).
* **APE:** Positionsfehler je Pose nach Ausrichtung (RMSE, Mittel, Median, Max) und Gierfehler.
* **RPE:** Posenpaare mit Wegabstand Δ ∈ {1 m, 5 m} entlang der GT; E = (gt_i⁻¹ ⊕ gt_j)⁻¹ ⊕ (est_i⁻¹ ⊕ est_j).
* **GT-Ausreißer:** 13 Schritte mit implizierter Geschwindigkeit > 3 m/s (Definition wie `check_data.py`), daran
  beteiligt 22 GT-Posen (Scans 1580–1584, 2354–2355, 2366–2369, 2520–2522, 2536–2537, 2541–2542, 2550–2551,
  2705–2706). Hauptergebnis mit allen gültigen GT-Posen, Sensitivität ohne diese 22 Posen.

### 5.2 Abdeckung

| | Wert |
|---|---|
| Scans im Datensatz / verarbeitet | 2 802 / 2 801 |
| geschätzte Posen (endlich) | 2 801 (100 %) |
| Scans mit GT-Pose | **2 796** (99,82 %) |
| Scans ohne GT-Pose | 5: 120, 298, 828, 1603, 2490 |
| GT-Posen ohne Ausreißer | 2 774 |
| RPE-Paare (alle gültigen GT) | Δ = 1 m: 2 760; Δ = 5 m: 2 628 |

### 5.3 APE (alle 2 796 gültigen GT-Posen)

| GT | Trajektorie | Ausrichtung | RMSE [m] | Mittel [m] | Median [m] | Max [m] | Gier-RMSE [°] | Gier-Max [°] |
|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | Startpose | 0,337 | 0,310 | 0,359 | 0,569 | 0,33 | 0,89 |
| laser | ICP-SLAM | SE(2) | **0,092** | 0,079 | 0,070 | 0,364 | 0,38 | 1,12 |
| laser | Radodometrie | Startpose | 1,897 | 1,689 | 1,749 | 2,803 | 0,79 | 1,46 |
| laser | Radodometrie | SE(2) | 0,223 | 0,196 | 0,216 | 0,445 | 2,51 | 4,04 |
| base_link | ICP-SLAM | Startpose | 0,356 | 0,330 | 0,338 | 0,629 | 0,33 | 0,89 |
| base_link | ICP-SLAM | SE(2) | 0,163 | 0,149 | 0,134 | 0,407 | 0,32 | 1,02 |
| base_link | Radodometrie | Startpose | 1,893 | 1,697 | 1,668 | 2,927 | 0,79 | 1,46 |
| base_link | Radodometrie | SE(2) | 0,217 | 0,201 | 0,217 | 0,488 | 2,41 | 3,94 |

### 5.4 RPE (alle gültigen GT-Posen)

| GT | Trajektorie | Δ | Paare | Transl.-RMSE [m] | Transl.-Median [m] | Transl.-Max [m] | Rot.-RMSE [°] | Rot.-Median [°] | Rot.-Max [°] |
|---|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | 1 m | 2 760 | 0,050 | 0,025 | 0,346 | 0,24 | 0,13 | 1,02 |
| laser | ICP-SLAM | 5 m | 2 628 | 0,066 | 0,041 | 0,361 | 0,34 | 0,22 | 1,11 |
| laser | Radodometrie | 1 m | 2 760 | 0,070 | 0,051 | 0,327 | 0,41 | 0,12 | 1,57 |
| laser | Radodometrie | 5 m | 2 628 | 0,232 | 0,223 | 0,424 | 0,62 | 0,37 | 2,03 |
| base_link | ICP-SLAM | 1 m | 2 760 | 0,081 | 0,038 | 0,446 | 0,23 | 0,13 | 1,00 |
| base_link | ICP-SLAM | 5 m | 2 628 | 0,183 | 0,080 | 0,506 | 0,34 | 0,21 | 1,17 |
| base_link | Radodometrie | 1 m | 2 760 | 0,083 | 0,050 | 0,430 | 0,41 | 0,12 | 1,49 |
| base_link | Radodometrie | 5 m | 2 628 | 0,256 | 0,222 | 0,544 | 0,63 | 0,38 | 2,01 |

### 5.5 Sensitivität ohne GT-Ausreißer (2 774 Posen, GT „laser“)

| Trajektorie | APE-SE(2)-RMSE / Max [m] | APE-Start-RMSE [m] | RPE 1 m RMSE / Max [m] | RPE 5 m RMSE [m] |
|---|---|---|---|---|
| ICP-SLAM | 0,091 / **0,248** (mit Ausreißern 0,364) | 0,336 | 0,047 / 0,296 (0,346) | 0,067 |
| Radodometrie | 0,223 / 0,401 (0,445) | 1,892 | 0,065 / 0,283 (0,327) | 0,238 |

Die RMSE-Werte ändern sich kaum (≤ 0,006 m); die **Maximalwerte** werden von den GT-Ausreißern bestimmt
(ICP-APE-Max 0,364 → 0,248 m). Maximalfehler sind daher nur mit diesem Vorbehalt zu interpretieren.

### 5.6 Weglängen (40 Hz, alle gültigen Posen)

GT (laser) 74,79 m, ICP-SLAM 75,24 m, Radodometrie 71,46 m. Hinweis: Die GT-Weglänge bei voller Rate ist durch
Rauschen und Ausreißer der GT verlängert; die Datenprüfung ergab bei 0,5-s-Abtastung ein Längenverhältnis
Odometrie/GT von 0,991. Weglängen bei voller Rate sind daher kein Genauigkeitsmaß.

### 5.7 Abbildungen (lokal, nicht versioniert – abgeleitete Daten, CC BY-ND)

| Datei in `results/icp_slam/auswertung_obs2801/` | Inhalt |
|---|---|
| `abb1_trajektorien.png` | GT, ICP-SLAM und Radodometrie im `gt_map`-Frame (SE(2)-ausgerichtet, GT „laser“), GT-Ausreißer markiert |
| `abb2_ape_zeit.png` | APE über der Zeit, Startposen- und SE(2)-Ausrichtung (Lücken = Scans ohne GT) |
| `abb3_rpe.png` | RPE-Verteilungen Translation/Rotation, Δ = 1 m und 5 m |
| `abb4_punktkarte.png` | vollständige 2D-Punktkarte mit Trajektorie |
| `abb5_occupancy_grid.png` | vollständiges Occupancy Grid mit Trajektorie und Endpunkten ≥ 30 m |

Farben aus der validierten Referenzpalette (Slot 1 Blau = ICP-SLAM, Slot 2 Orange = Radodometrie, GT neutral) mit
zusätzlicher Unterscheidung über die Linienart. Das Palettenprüfskript konnte nicht ausgeführt werden (Node.js nicht
installiert; Installation nicht freigegeben).

## 6. Laufzeit und Speicher

| | A | B |
|---|---|---|
| Kartenaufbauzeit gesamt (`log_times.txt`) | 755,9 ms | 599,4 ms |
| je Scan-Schritt Mittel / Median / 95 % / Max | 0,26 / 0,017 / 1,71 / 12,75 ms | 0,20 / 0,016 / 1,45 / 5,87 ms |
| je Odometrie-Schritt Max | 0,06 ms | 0,10 ms |
| Speicher Start / Ende / Max | 42,9 / 58,9 / 73,0 MiB | 43,3 / 113,7 / 130,1 MiB |
| Gesamtdauer inkl. 3D-Visualisierung | 1 827,9 s | 1 737,1 s |

Einordnung: Die Kartenaufbauzeit misst nur `processObservation`; ICP läuft nur nach 0,2 m bzw. 5°. Die
Echtzeitanforderung (25 ms je Scan) wird mit großem Abstand eingehalten (Max. 12,75 ms). Dass B trotz Grid in Summe
schneller war, ist Messrauschen: Während Lauf A liefen parallel Auswertungsarbeiten auf demselben Rechner, B lief ohne
Nebenlast; es gibt je Konfiguration nur einen Lauf. Belastbar ist der **Speichermehrbedarf des Grids (+55 MiB am Ende,
+57 MiB im Maximum)**. Die Gesamtdauer wird von der 3D-Visualisierung bestimmt und ist kein Leistungsmaß.

## 7. Einschränkungen

1. **Laserbasierte GT:** Die GT stammt aus denselben Laserdaten (hector_mapping-Variante); sie ist kein unabhängiges
   Referenzsystem und begünstigt laserbasierte Verfahren gegenüber den Visual-SLAM-Verfahren der Gruppe.
2. **GT-Qualität:** 13 Ausreißer-Ereignisse (bis 18 cm in 25 ms), vor allem auf der Rückfahrt; 5 fehlende Posen.
   Maximalwerte sind ausreißerbestimmt (5.5).
3. **GT-Frame-Interpretation:** Die Ergebnisse stützen „laser“, die Festlegung ist mit der Gruppe abzustimmen.
4. **Kein Schleifenschluss:** `icp-slam` hat keine globale Optimierung; die Sequenz hat keine geschlossene Schleife,
   nur eine Rückfahrt von ≈10 m.
5. **Ein Lauf je Konfiguration:** keine Streuungsangabe der Laufzeiten; ICP selbst ist deterministisch (A = B bitgleich).
6. **Scan 0** fehlt (keine Odometrie ohne Extrapolation).
7. **Grid:** nur 62 Keyframes eingefügt; Endpunkte ≥ 30 m fehlen im Grid; die Zellschwelle „belegt“ (p < 0,5) ist
   beschreibend und mit der Gruppe abzustimmen.
8. Bewertung nur in 2D (SE(2)); Höhe von `base_link` unbekannt, Scanebene ≈2° geneigt.

## 8. Reproduktion

```powershell
.\.venv\Scripts\python.exe src\rawlog_obs_writer.py --count 2801 --name corridor1-3_obs2801
.\.venv\Scripts\python.exe src\validate_obs_rawlog.py --name corridor1-3_obs2801 --referenz corridor1-3_test200
.\.venv\Scripts\python.exe src\run_icp_slam.py --config config/icp_slam/obs2801_A_classic.ini --timeout 10800
.\.venv\Scripts\python.exe src\run_icp_slam.py --config config/icp_slam/obs2801_B_classic_grid.ini --timeout 10800
.\.venv\Scripts\python.exe src\check_icp_run.py --run results/icp_slam/obs2801_A_classic --name corridor1-3_obs2801
.\.venv\Scripts\python.exe src\check_icp_run.py --run results/icp_slam/obs2801_B_classic_grid --name corridor1-3_obs2801
.\.venv\Scripts\python.exe src\compare_icp_runs.py --a results/icp_slam/obs2801_A_classic --b results/icp_slam/obs2801_B_classic_grid --out results/icp_slam/compare_obs2801_A_vs_B
.\.venv\Scripts\python.exe src\auswertung_baseline.py --a results/icp_slam/obs2801_A_classic --b results/icp_slam/obs2801_B_classic_grid --name corridor1-3_obs2801 --out results/icp_slam/auswertung_obs2801
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Automatisierte Tests am 27.11.2026: **44/44 bestanden** (inkl. Bag-Integrationstests). Originaldaten unverändert
(SHA-256 der Bag und der CARMEN-Dateien geprüft).

## 9. Bekannte Einschränkungen und offene Entscheidungen (Gesamtübersicht, Stand Checkpoint 27.11.2026)

### 9.1 Einschränkungen der Ergebnisse

| # | Einschränkung | Auswirkung | Details |
|---|---|---|---|
| E1 | GT laserbasiert (hector_mapping-Variante aus denselben Laserdaten) | kein unabhängiges Referenzsystem; begünstigt LiDAR-Verfahren im Gruppenvergleich | 7/1 |
| E2 | 13 GT-Ausreißer-Ereignisse (22 Posen), 5 fehlende GT-Posen | Maximalwerte ausreißerbestimmt; RMSE robust (≤ 0,006 m) | 5.2, 5.5 |
| E3 | GT-Frame-Interpretation datenbasiert erschlossen | Ergebnisse stützen „laser“; nicht von den Datensatzautoren bestätigt | 5.3, 5.4 |
| E4 | `icp-slam` ohne Schleifenschluss/globale Optimierung | Drift bleibt erhalten (Startposen-APE 0,337 m) | 7/4 |
| E5 | ein Lauf je Konfiguration | keine Streuung der Laufzeiten; Zeitsumme A > B ist Messrauschen (Lauf A mit Nebenlast) | 6 |
| E6 | Scan 0 nicht verarbeitet | 2 801 statt 2 802 Scans (keine Odometrie ohne Extrapolation) | 2.1 |
| E7 | Grid nur aus 62 Keyframes; kein Keyframe zwischen t ≈ 50,7 und 57,4 s (Stillstand) | Grid-Dichte abhängig von den Einfügeschwellen 1,2 m / 45° | 4.1 |
| E8 | `maxDistanceInsertion = 30` | Endpunkte von 0,39 % der Keyframe-Strahlen (ferne Stirnwände) fehlen im Grid; 63 ihrer Zellen „frei“ | 4.3 |
| E9 | Zellklasse „belegt“ = p < 0,5 nur beschreibend | Kartenmetriken hängen von der Schwelle ab | 4.2 |
| E10 | nur 2D (SE(2)); Scanebene ≈2° geneigt; Höhe von `base_link` unbekannt | Vergleich mit 3D-Visual-SLAM nur über eine Schicht möglich | 7/8 |
| E11 | Weglängen bei 40 Hz durch GT-Rauschen verlängert | kein Genauigkeitsmaß | 5.6 |
| E12 | MRPT-Kartenframe = Odometrie-Frame (nicht erster Scan) | Karten/Trajektorien müssen für den Vergleich ausgerichtet werden | 5.1 |
| E13 | Zeitprüfung der Textausgaben im Validator in double-Arithmetik | theoretisch bis ≈1,18·10⁻⁶ s bei Toleranz 1·10⁻⁶ s (gemessen 9,5·10⁻⁷ s); binäre Zeitstempel exakt geprüft. **Validator bleibt auf Wunsch unverändert** | 2.2 |
| E14 | Palettenprüfskript (Node.js) nicht ausführbar | Farben aus der validierten Referenzpalette, zusätzlich Linienart als Unterscheidung | 5.7 |
| E15 | Visualisierung `SHOW_PROGRESS_3D_REAL_TIME=1` (offizieller Wert) | Gesamtdauer ≈30 min statt Rechenzeit < 1 s; Gesamtdauer kein Leistungsmaß | 6 |

### 9.2 Technische Befunde und Umgehungen (dokumentiert, keine offenen Fehler)

* RawLogViewer-CARMEN-Import setzt keine Aktions-Zeitstempel → CARMEN-Rawlog für `icp-slam` 2.14.12 nicht
  verwendbar; bleibt als validierte Referenz ([mrpt_setup.md](mrpt_setup.md) 9.8). Ersetzt durch den eigenen
  Observations-only-Writer (Abschnitt 10).
* MRPT-Fehler `rawlog-edit --export-txt` (fehlendes Pfadtrennzeichen) → Aufruf im Ordner des Rawlogs (10.4).
* `icp-slam` schreibt Protokolle erst nach dem Schließen des 3D-Fensters → Startskript schließt das Fenster (10.5).
* Kartendateien mit Namensraum im Dateinamen; `createDirectory` nicht rekursiv (10.5, 9.8).
* Nicht verwendete, aber erhaltene Nachweise: `config/icp_slam/test200_*.ini` (CARMEN-Weg), archivierte
  Fehlversuche unter `results/icp_slam/_failed_attempts/` und `results/rawlog/*/archive_*`, erster Vergleichsbericht
  `compare_obs200_A_vs_B/` (englisch, falsche Achsenbeschriftung; maßgeblich `_v2`).
* Ältere Skripte aus Oktober (Datenaufbereitung, CARMEN-Weg) haben englische Kommentare; zur Unveränderlichkeit der
  validierten Datenaufbereitung nicht übersetzt.

### 9.3 Offene Entscheidungen

| # | Entscheidung | Wer | Stand |
|---|---|---|---|
| O1 | Gemeinsamer Bezugsframe (Vorschlag `gt_map`, SE(2)-Ausrichtung ohne Skalierung) | Gruppe | offen |
| O2 | GT-Frame-Interpretation (Ergebnisse stützen „laser“) | Gruppe | offen |
| O3 | Kartenaustauschformat (Vorschlag PGM/YAML) und Trajektorienformat (Vorschlag TUM) | Gruppe | offen |
| O4 | Bewertungsmetriken (APE/RPE-Varianten, Δ-Werte, Kartenmetriken) und Zellschwelle „belegt“ | Gruppe | offen |
| O5 | Umgang mit Endpunkten > 30 m bzw. Wert von `maxDistanceInsertion` im Kartenvergleich | Gruppe | offen |
| O6 | Höhe/Dicke der Visual-SLAM-Schicht (Vorschlag: Laserhöhe ≈ `base_link` + 0,998 m, 10 cm) | Gruppe | offen |
| O7 | Umgang mit GT-Ausreißern im Gruppenvergleich (Haupt- vs. Sensitivitätsvariante) | Gruppe | offen |
| O8 | Exakte Zeitprüfung der Textausgaben im Validator (E13) | Nutzer | **zurückgestellt** (Validator unverändert) |
| O9 | Parameterstudie inkl. Variante C (ICP gegen das Grid) | Nutzer | **nicht gestartet**, erst nach Abstimmung der Baseline |
| O10 | Übernahme des Stands in das Gruppen-Repository (Branch `Ali`, ohne abgeleitete Daten) | Nutzer | offen; Gruppen-Repo unverändert |
| O11 | Push des lokalen Repositorys nach GitHub | Nutzer | offen; kein Push erfolgt |

## Quellen

* X. Shi et al., „Are We Ready for Service Robots? The OpenLORIS-Scene Datasets for Lifelong SLAM“, ICRA 2020 (Datensatz, CC BY-ND 4.0).
* J. Sturm et al., „A Benchmark for the Evaluation of RGB-D SLAM Systems“, IROS 2012 (ATE/RPE).
* S. Umeyama, „Least-Squares Estimation of Transformation Parameters Between Two Point Patterns“, IEEE TPAMI 13(4), 1991.
* P. J. Besl, N. D. McKay, „A Method for Registration of 3-D Shapes“, IEEE TPAMI 14(2), 1992.
* MRPT 2.14.12, Quellcode https://github.com/MRPT/mrpt/tree/2.14.12 (u. a. `ICP_SLAM_App.cpp`, `CMetricMapBuilderICP.cpp`,
  `CRobot2DPoseEstimator.cpp`, `COccupancyGridMap2D_insert.cpp`, `Clock.cpp`).
