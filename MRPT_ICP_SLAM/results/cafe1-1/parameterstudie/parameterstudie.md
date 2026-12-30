# Parameterstudie MRPT ICP-SLAM auf cafe1-1

Erzeugt mit `src/cafe_studie.py`; Methodik `src/eval_gruppe.py`.

| Variante | Änderung | n | identisch | ATE RMSE [m] | ATE Max [m] | RPE 1 s [m] | RPE 1 s [°] | s | F1 raw | F1 corr | Karteneinträge |
|---|---|---|---|---|---|---|---|---|---|---|---|
| radodometrie (kein ICP) | – | 1 | – | 0.120 | 0.233 | 0.048 | 0.666 | 1.014 | – | – | – |
| baseline | – | 3 | ja | 0.063 | 0.165 | 0.034 | 0.565 | 0.994 | 0.529 | 0.745 | 26 |
| loc0.05 | localizationLinDistance=0.05 | 2 | ja | 0.128 | 0.267 | 0.038 | 1.026 | 0.981 | 0.477 | 0.645 | 26 |
| loc0.5 | localizationLinDistance=0.5 | 2 | ja | 0.059 | 0.161 | 0.033 | 0.560 | 1.002 | 0.529 | 0.741 | 26 |
| ins0.5 | insertionLinDistance=0.5 | 2 | ja | 0.051 | 0.149 | 0.031 | 0.472 | 1.004 | 0.498 | 0.726 | 53 |
| ins2.0 | insertionLinDistance=2.0 | 2 | ja | 0.048 | 0.170 | 0.032 | 0.551 | 1.003 | 0.512 | 0.733 | 18 |
| dec1 | corresponding_points_decimation=1 | 2 | ja | 0.049 | 0.172 | 0.029 | 0.466 | 1.005 | 0.503 | 0.729 | 26 |
| dec10 | corresponding_points_decimation=10 | 2 | ja | 0.047 | 0.180 | 0.040 | 0.690 | 1.000 | 0.497 | 0.729 | 26 |
| thr0.15 | thresholdDist=0.15 | 2 | ja | 0.128 | 0.242 | 0.046 | 1.017 | 0.982 | 0.485 | 0.664 | 26 |
| thr0.6 | thresholdDist=0.6 | 2 | ja | 0.059 | 0.159 | 0.033 | 0.528 | 1.007 | 0.503 | 0.727 | 26 |
| lm | ICP_algorithm=icpLevenbergMarquardt | 2 | ja | 0.060 | 0.166 | 0.036 | 0.541 | 1.005 | 0.514 | 0.734 | 26 |
| gridmatch | matchAgainstTheGrid=1 | 2 | ja | 0.051 | 0.146 | 0.029 | 0.457 | 1.002 | 0.507 | 0.730 | 26 |
