# Datensatz: OpenLORIS-Scene, Sequenz `cafe1-1`

Quelle: Shi et al., „Are We Ready for Service Robots? The OpenLORIS-Scene Datasets for Lifelong SLAM“, ICRA 2020 (DOI 10.1109/ICRA40945.2020.9196638, arXiv 1911.05603). Lizenz CC BY-ND 4.0: Rohdaten nicht ins Repo legen, keine veränderten Datensätze verbreiten. Der Visualizer enthält verkleinerte Kamerabilder mit Quellenangabe.

**Download:** `python data/download_openloris.py` (Hugging Face, 7,5 GB; Google-Drive-Links sind laut offizieller Seite seit Dezember 2025 ungültig).

## Szene
„Café“ ist eine von fünf Umgebungen des Datensatzes. Ein Serviceroboter (Segway Deliverybot S1) fährt durch ein eingerichtetes Café. In den Bildern sieht man Bücherregale, Tische, Glastüren, Fenster mit Gegenlicht und sitzende Personen; bei Drehungen tritt Bewegungsunschärfe auf (z. B. um Frame 900). Die Szenenbeschreibung stammt aus eigener Sichtung, der Rest aus Paper und Messung.

| Eigenschaft | Wert | Herkunft |
|---|---|---|
| Dauer / Farbbilder | 56,94 s / 1708 (30 Hz) | gemessen |
| Bahn | Hin- und Rückfahrt mit Wendeschleife am fernen Ende (ca. 26–32 s) | gemessen |
| Ausdehnung | 10,75 m × 2,99 m | gemessen |
| Weglänge (Ground Truth, 0,5-s-Raster) | 26,8 m (bei voller Rate 30,5 m wegen Rauschen) | gemessen |
| Abstand Start–Ende | 0,19 m | gemessen |
| Blickwinkel bei Wiederkehr (< 1 m, > 10 s) | mindestens 122°, Median 164° | `analysis/revisit_check.py` |

## Sensoren und Dateien
| Datei | Inhalt |
|---|---|
| `color/`, `color.txt` | RealSense D435i, 848 × 480, 30 Hz |
| `aligned_depth/`, `aligned_depth.txt` | Tiefe im Farbkamera-Frame, 848 × 480, `uint16` |
| `groundtruth.txt` | 2281 Posen, 40 Hz, `t x y z qx qy qz qw` |
| `odom.txt` | Radodometrie |
| `sensors.yaml`, `trans_matrix.yaml` | Intrinsik, Extrinsik |

- **Tiefenskala:** Millimeter, also `z = Pixelwert / 1000` in m; 0 = keine Messung.
- **Intrinsik Farbe:** fx = 611,451, fy = 611,486, cx = 433,204, cy = 249,473. Achtung: In `sensors.yaml` lautet die Reihenfolge **fx, cx, fy, cy**.
- **Assoziation:** nächster Nachbar, höchstens 20 ms. Größte Abweichung Farbe–Tiefe 4,5 ms, größte Lücke zwischen Bildern 37,8 ms. Alle 1708 Paare sind verwendbar.
- **Tiefenfehler:** Die Tiefe ist systematisch zu kurz, um rund 10 % ab 3 m (`analysis/depth_bias.py`).

## Ground Truth
- Erzeugt aus dem 2D-LiDAR (Hokuyo UTM-30LX) mit einer Variante von Hector Mapping; laut Paper 3 cm ATE gegen ein Motion-Capture-System.
- Eben: z = 0, nur Gierwinkel. Deshalb werden Trajektorien in der Ebene bewertet.
- **Frame:** Der Datensatz deklariert `base_link`. Unsere Tests sprechen für den **Laser**, der laut `/tf_static` der ROS-Bags bei (0,1435; −0,0964; 0,998) m über `base_link` sitzt (von Ali aus corridor1-3 ausgelesen). Die Auswertung rechnet jede Trajektorie in diesen Punkt um. Details: `docs/ANNAHMEN.md`, A1.
