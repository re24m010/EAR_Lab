# Prüfbericht: Gegenprüfung der MRPT-ICP-Ergebnisse auf cafe1-1

30.12.2026 · geprüft wird die Übergabe der fünf Ergebnisdateien an Raffael (`ali_mrpt_icp_cafe1-1_intern_2026-12-30.zip`)

## Entscheidung: **GO**

Raffaels unveränderte Auswertungssoftware liest unsere Dateien fehlerfrei und liefert **dieselben Werte** wie unsere Auswertung:
50 von 50 Kennzahlen stimmen auf die ausgegebenen 6 Stellen überein, die umgerechnete Karte in allen 108 576 Zellen.

**Bedingung:** Übergabe nur intern. Ob Trajektorien und Karte öffentlich ins Repo dürfen (CC BY-ND 4.0), muss die Gruppe vorher klären.

## 1. Prüfaufbau

| Punkt | Stand |
|---|---|
| Software | Arbeitskopie `EAR_Lab_gegenpruefung` von Branch `raffael`, Commit `d955f23` (= aktueller Stand auf GitHub); kein Programmcode geändert |
| Umgebung | eigene `.venv`, Python 3.12, alle 10 Pakete exakt nach `requirements.txt` (evo 1.38.1, SciPy 1.18.1, OpenCV 5.1.0) |
| RGB-D-Paket | lokal nicht vorhanden; geladen von Hugging Face, 7 466 711 040 B, SHA-256 `6f42810f…43899` stimmt mit der Quelle überein; mit Raffaels Skript entpackt und als vollständig bestätigt (1 708 Bildpaare, 2 281 GT-Posen) |
| Ergebnisdateien | aus dem ZIP übernommen, byte-gleich zu `results/ali_mrpt_icp/` |
| Lauf | `eval/run_all.py`, Rückgabecode 0, 36 s, „ohne Fehler“ |

## 2. Vergleich der Metriken

| Kennzahl | unsere Auswertung | Original | Abweichung |
|---|---|---|---|
| ATE RMSE, volle Fahrt | 0,062808 m | 0,062808 m | keine |
| ATE Mittel / Median / Max | 0,055313 / 0,055224 / 0,164902 m | gleich | keine |
| RPE 1 s, Translation | 0,033910 m | 0,033910 m | keine |
| RPE 1 s, Rotation | 0,564798° | 0,564798° | keine |
| Coverage | 100 % | 100 % | keine |
| Maßstab s | 0,993656 | 0,993656 | keine |
| ATE / RPE, erste 300 Bilder | 0,016753 / 0,021520 m | gleich | keine |
| ATE bei GT = `base_link` | 0,207577 m | 0,207577 m | keine |

| Karte | Referenz | unsere Auswertung | Original | Abweichung |
|---|---|---|---|---|
| Precision | raw / corr | 0,744537 / 0,878674 | gleich | keine |
| Recall | raw / corr | 0,409901 / 0,646465 | gleich | keine |
| F1 | raw / corr | 0,528719 / 0,744892 | gleich | keine |
| Chamfer Distance | raw / corr | 0,126457 / 0,078245 m | gleich | keine |
| IoU | raw / corr | 0,086509 / 0,205670 | gleich | keine |
| F1-Zufallsniveau | raw / corr | 0,175450 / 0,195900 | gleich | keine |

„Keine“ heißt: gleich im Rahmen der 6 gültigen Stellen der Original-CSV (größter relativer Unterschied 3,3·10⁻⁶, reine Rundung).
Alle 50 Werte: `results/cafe1-1/gegenpruefung/vergleich.json`, erzeugt mit `src/gegenpruefung_vergleich.py`.

**Kontrollen**

* **Umgebung:** Der Neulauf reproduziert 1 036 von 1 036 geprüften Zahlen aus Raffaels veröffentlichten Tabellen. Die aus den Tiefenbildern
  neu berechneten Referenzkarten und die Sichtmaske sind zellweise identisch. Die Zeilen zu `cafe1-2` hat die Software mangels Datensatz
  unverändert übernommen, sie sind also nicht neu gerechnet.
* **Eingangsdaten:** Ground Truth und Odometrie des RGB-D-Pakets gleichen unserer Extraktion aus der ROS-Bag (Zeitstempel exakt,
  Posen bis auf 5·10⁻¹⁰, Rundung).
* **Unsere Messergebnisse:** Prüfsummen vor und nach der Gegenprüfung gleich.

**Nur in der Originalsoftware:** Nach starrer Nachregistrierung beträgt F1 0,543 (raw) und 0,735 (corr); die Verschiebung ist höchstens 8 cm, die Drehung
höchstens 0,3°. Die Karte liegt also schon ohne Nachregistrierung richtig. Dass F1 gegen `corr` dabei von 0,745 auf 0,735 sinkt, ist kein
Fehler: Die Registrierung minimiert den Abstand unserer Zellen zur Referenz, nicht F1.

## 3. Abweichungen und Befunde

| Nr. | Befund | Ursache | Bewertung |
|---|---|---|---|
| B1 | Zahlenabweichungen | – | **keine gefunden** |
| B2 | Größter Positionsfehler 0,165 m bei 47,5 s; zur selben Zeit haben auch die anderen Verfahren eine Spitze | Sprung der Ground Truth (8,9 cm in 25 ms bei 47,4 s) | Ohne das Fenster 46,8–48,2 s: Maximum 0,138 m, ATE 0,062 statt 0,063 m. Messwert bleibt, Einordnung in Texten ergänzt |
| B3 | In der Übersichtsgrafik wirkt unsere Karte größer als die der Kameraverfahren | Der Laser misst weiter (bis 30 m) | bewertet wird nur der Sichtbereich der Kamera; kein Fehler |
| B4 | Recall gegen `raw` nur 0,41 | Der Laser sieht eine Ebene, die Referenz ist eine 10 cm dicke Schicht mit breiteren Wänden | erwartbar, kein Fehler |
| B5 | Paperentwurf nennt „up to 270°“ | Sensorangabe aus dem Datensatzpaper; die Bag enthält 180° | Hinweis an Raffael |
| B6 | Open3D (volle Fahrt) und RBPF fehlen | Ergebnisse liegen noch nicht vor | betrifft unsere Übergabe nicht |

## 4. Sichtprüfung

| Gegenstand | Ergebnis |
|---|---|
| Trajektorien (voll, 300 Bilder) | MRPT ICP folgt der Ground Truth einschließlich Wendeschleife; Start, Richtung und Maßstab stimmen |
| Fehler über der Zeit | kein Auseinanderlaufen; am Ende rund 3 cm; Spitze siehe B2 |
| Karten und Überlagerung | Wände, Säulen und Rundung liegen auf der Referenz; nicht gespiegelt oder verdreht |
| Eigene Abbildungen | zeigen dasselbe wie die Originalabbildungen |
| Folien (5) | aus der PPTX exportiert: kein Textüberlauf, Umlaute, Achsen und Legenden lesbar, Zahlen stimmen mit dem Original überein |

## 5. Was die Prüfung nicht abdeckt

* Sie bestätigt die **Auswertung**, nicht die Unabhängigkeit der Referenz: Die Ground Truth stammt aus demselben Laser und begünstigt LiDAR-Verfahren.
* Der SLAM-Lauf wurde dafür nicht wiederholt; seine Wiederholbarkeit ist durch drei byte-identische Läufe belegt.
* Eine Sequenz, ein Roboter. Laufzeiten verschiedener Rechner sind nicht vergleichbar.
* Das gemeinsame Paper wurde nicht als PDF gebaut (`run_all.py` ohne `--paper`).
