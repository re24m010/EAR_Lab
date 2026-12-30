# MRPT ICP-SLAM auf OpenLORIS-Scene

Teilprojekt von Ali Bagheri im EAR-LAB (FH Technikum Wien), Gruppen-Repository `re24m010/EAR_Lab`, Branch `Ali`.
2D-LiDAR-SLAM mit MRPT 2.14.12, nativ unter Windows 11, ohne ROS und ohne WSL.

## Ergebnis auf cafe1-1 (gemeinsame Sequenz)

| Verfahren | ATE RMSE [m] | RPE je 1 s [m] | Maßstab s |
|---|---|---|---|
| **MRPT ICP** | **0,063** | **0,034** | 0,994 |
| Radodometrie | 0,120 | 0,049 | 1,014 |
| RTAB-Map (Raffael) | 0,530 | 0,078 | 1,152 |
| RTAB-Map, Tiefe korrigiert (Raffael) | 0,151 | 0,038 | 1,032 |

Methodik: Raffaels gemeinsame Auswertung (Branch `raffael`), SE(2)-Ausrichtung ohne Skalierung, RPE über 1 s, Karten mit 0,05 m.
Mit der unveränderten Originalsoftware gegengeprüft: [Prüfbericht](documentation/pruefbericht_cafe1-1.md).

**Beim Lesen beachten**

* **Ground Truth aus demselben Laser:** Sie ist keine unabhängige Referenz und begünstigt LiDAR-Verfahren. Genauigkeit laut Paper rund 3 cm.
* **Laser-Sichtwinkel 180°:** Die Bag enthält 720 Strahlen von −90° bis +89,75°, nicht die 270° aus dem Datensatzpaper.
* MRPT nutzt die Radodometrie als Startwert, RTAB-Map nicht.

Details, Karten- und Parameterstudie: [documentation/cafe1-1.md](documentation/cafe1-1.md).
Frühere Baseline auf corridor1-3: [documentation/ergebnisbericht_baseline.md](documentation/ergebnisbericht_baseline.md).

## Datensatz-Lizenz und veröffentlichte Inhalte

OpenLORIS-Scene steht unter [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). Dieses öffentliche Repository enthält deshalb
nur Code, Konfiguration, Dokumentation und aggregierte Kennzahlen.

| Nicht enthalten | Bezug |
|---|---|
| Bag-Dateien, extrahierte Scans und Posen, Rawlogs | Originaldatei laden, Skripte ausführen |
| geschätzte Trajektorien, Karten, Abbildungen, Folien, fertiger Visualizer | entstehen lokal mit den Skripten; Weitergabe in der Gruppe intern |
| Laufprotokolle (`run_meta.json`, Konsolenausgaben) | entstehen beim Lauf |

Einige Dokumente verweisen auf solche lokalen Dateien.

## Installation

Voraussetzungen: Windows 11, Python 3.12, Git, rund 10 GB freier Speicher.

```powershell
git clone --branch Ali https://github.com/re24m010/EAR_Lab.git
cd EAR_Lab\MRPT_ICP_SLAM
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

* **Datensatz:** `rosbag/cafe1-1_2-rosbag.tar` von https://huggingface.co/datasets/shixuesong/openloris-scene laden und `cafe1-1.bag` nach
  `dataset\` entpacken. SHA-256 der Bag: `8ff8baf39a7a4ed95423a086d68612a61f94e9a8c4b83a5eaedcae13b1351deb`.
* **MRPT 2.14.12:** nach `tools\MRPT` installieren, siehe [documentation/mrpt_setup.md](documentation/mrpt_setup.md).

## Ausführung

Alle Befehle für cafe1-1 stehen in [documentation/cafe1-1.md, Abschnitt 7](documentation/cafe1-1.md#7-reproduktion). Tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Ohne Bag-Datei werden die Bag-Integrationstests übersprungen.

Nach einem vollständigen Lauf zusätzlich möglich:

| Skript | Ergebnis | braucht außerdem |
|---|---|---|
| `src/visualizer_erstellen.py` | `visualizer/cafe1-1_mrpt_icp.html`: animierte Fahrt mit Scans, Kartenaufbau und Bahnen | – |
| `src/eval_gruppe.py`, `src/cafe_studie.py`, `src/cafe_abbildungen.py` | Kennzahlen und Abbildungen | Klon des Branches `raffael` als `EAR_Lab_raffael` neben diesem Projektordner |
| `src/cafe_folien.ps1` | deutsche Folien | PowerPoint |

## Aufbau

| Ordner | Inhalt |
|---|---|
| `src/` | Datenaufbereitung, Rawlog-Writer, Start und Prüfung von `icp-slam`, Auswertung (`cafe_*.py`, `eval_gruppe.py` für cafe1-1) |
| `config/` | Datensatzpfade und alle `icp-slam`-Konfigurationen |
| `tests/` | unittest |
| `visualizer/` | leere Vorlage des Visualizers ohne Daten |
| `documentation/` | Methodik, Ergebnisse, MRPT-Einrichtung, englische Paper-Texte |
| `results/` | aggregierte Kennzahlen und Prüfberichte |

## Wissenschaftliche Quellen

1. X. Shi, D. Li, P. Zhao, Q. Tian, Y. Tian, Q. Long, C. Zhu, J. Song, F. Qiao, L. Song, Y. Guo, Z. Wang, Y. Zhang, B. Qin,
   W. Yang, F. Wang, R. H. M. Chan, Q. She, „Are We Ready for Service Robots? The OpenLORIS-Scene Datasets for Lifelong SLAM“,
   *IEEE International Conference on Robotics and Automation (ICRA)*, 2020. arXiv:1911.05603.
   Datensatz: https://huggingface.co/datasets/shixuesong/openloris-scene, Lizenz CC BY-ND 4.0.
   (Autoren und Titel laut arXiv-Metadaten; Angabe „ICRA 2020“ laut arXiv-Kommentar der Autoren.)
2. J. L. Martínez, J. González, J. Morales, A. Mandow, A. J. García-Cerezo, „Mobile Robot Motion Estimation by 2D Scan Matching
   with Genetic and Iterative Closest Point Algorithms“, *Journal of Field Robotics*, 23(1), 2006. doi:10.1002/rob.20104.
3. P. J. Besl, N. D. McKay, „A Method for Registration of 3-D Shapes“, *IEEE Transactions on Pattern Analysis and Machine
   Intelligence*, 14(2), 1992. doi:10.1109/34.121791.
4. S. Kohlbrecher, O. von Stryk, J. Meyer, U. Klingauf, „A Flexible and Scalable SLAM System with Full 3D Motion Estimation“,
   *IEEE International Symposium on Safety, Security, and Rescue Robotics (SSRR)*, 2011 (hector_mapping).
5. S. Umeyama, „Least-Squares Estimation of Transformation Parameters Between Two Point Patterns“, *IEEE Transactions on Pattern
   Analysis and Machine Intelligence*, 13(4), 1991 (Trajektorienausrichtung).
6. J. Sturm, N. Engelhard, F. Endres, W. Burgard, D. Cremers, „A Benchmark for the Evaluation of RGB-D SLAM Systems“,
   *IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, 2012 (Definition von ATE/RPE).
7. MRPT – Mobile Robot Programming Toolkit, Version 2.14.12: https://github.com/MRPT/mrpt ;
   Anwendung `icp-slam`: https://docs.mrpt.org/reference/latest/page_app_icp-slam.html

Die bibliografischen Details von [2]–[6] (Autorenreihenfolge, Seitenzahlen) werden vor der Verwendung im Bericht anhand der Originalquellen geprüft.

BibTeX für den Datensatz [1]:

```bibtex
@inproceedings{shi2020openloris,
  title     = {Are We Ready for Service Robots? The {OpenLORIS-Scene} Datasets for Lifelong {SLAM}},
  author    = {Shi, Xuesong and Li, Dongjiang and Zhao, Pengpeng and Tian, Qinbin and Tian, Yuxin and Long, Qiwei
               and Zhu, Chunhao and Song, Jingwei and Qiao, Fei and Song, Le and Guo, Yangquan and Wang, Zhigang
               and Zhang, Yimin and Qin, Baoxing and Yang, Wei and Wang, Fangshi and Chan, Rosa H. M. and She, Qi},
  booktitle = {IEEE International Conference on Robotics and Automation (ICRA)},
  year      = {2020},
  eprint    = {1911.05603},
  archivePrefix = {arXiv}
}
```
