# Gegenprüfung mit der Original-Auswertungssoftware (für Raffael)

Stand 30.12.2026. Ali hat `eval/run_all.py` (Commit `d955f23`) mit diesen Dateien bereits unverändert ausgeführt; alle Werte unten stammen
daraus und gleichen Alis eigener Auswertung ([pruefbericht_cafe1-1.md](pruefbericht_cafe1-1.md)). Der Ablauf dient zur Übernahme.

## Ablauf

1. `ali_mrpt_icp_cafe1-1_intern_2026-12-30.zip` in `results/` entpacken. Es entsteht `results/ali_mrpt_icp/` mit fünf Dateien.
2. `.venv\Scripts\python eval\run_all.py` ausführen.
3. Mit den erwarteten Werten vergleichen. Bitte melden, wenn etwas um mehr als die letzte Stelle abweicht.

| Kennzahl | volle Fahrt | erste 300 Bilder |
|---|---|---|
| zugeordnete Posen | 2 277 | 399 |
| ATE RMSE / Max (m) | 0,0628 / 0,1649 | 0,0168 / 0,0541 |
| RPE 1 s (m / °) | 0,0339 / 0,565 | 0,0215 / 0,246 |
| Maßstab s | 0,994 | 1,005 |
| Abdeckung | 100 % | 100 % |
| ATE bei GT = `base_link` (m) | 0,208 | 0,054 |

| Karte | belegte Zellen | IoU | Präzision | Trefferquote | F1 | Zufall | Chamfer (m) |
|---|---|---|---|---|---|---|---|
| gegen `raw` | 1 327 | 0,087 | 0,745 | 0,410 | 0,529 | 0,175 | 0,126 |
| gegen `corr` | 1 327 | 0,206 | 0,879 | 0,646 | 0,745 | 0,196 | 0,078 |

F1 nach Nachregistrierung (`f1_reg`): 0,543 gegen `raw`, 0,735 gegen `corr`.

## Hinweise

* **Nur intern:** Bitte Trajektorien und Karte nicht ins öffentliche Repo übernehmen, bevor die Lizenzfrage (CC BY-ND 4.0) in der Gruppe geklärt ist.
* **A2 bestätigt:** Alle 8 Transformationen in `/tf_static` sind bei cafe1-1 und corridor1-3 identisch.
* **Sichtwinkel:** Im Paperentwurf bitte „up to 270°“ durch 180° ersetzen; die Bag enthält nur 720 Strahlen.
* **Folie 3 der Gruppenpräsentation**, Zelle „[ALI ergänzen]“: „keine; Ausrichtung an gemeinsamer Karte“.
