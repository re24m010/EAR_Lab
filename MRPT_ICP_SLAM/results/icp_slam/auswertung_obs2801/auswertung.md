# Auswertung icp-slam-Baseline: corridor1-3_obs2801

- Lauf A: `results\icp_slam\obs2801_A_classic`, Lauf B: `results\icp_slam\obs2801_B_classic_grid`
- MRPT-Kartenframe = Odometrie-Frame (Laser); Trajektorien: geschätzte Laserposen nach jedem Scan

## Abdeckung

```
{
  "scans_im_datensatz": 2802,
  "scans_im_rawlog": 2801,
  "scan_indizes": [
    1,
    2801
  ],
  "ausgelassen": "Scan 0 (23,8 ms vor der ersten Odometriemessung; keine Extrapolation)",
  "geschaetzte_posen_endlich": 2801,
  "scans_mit_gt": 2796,
  "scans_ohne_gt": [
    120,
    298,
    828,
    1603,
    2490
  ],
  "gt_ausreisser_ereignisse": 13,
  "gt_posen_an_ausreissern": 22,
  "scans_an_gt_ausreissern": [
    1580,
    1581,
    1582,
    1583,
    1584,
    2354,
    2355,
    2366,
    2367,
    2368,
    2369,
    2520,
    2521,
    2522,
    2536,
    2537,
    2541,
    2542,
    2550,
    2551,
    2705,
    2706
  ],
  "posen_ohne_ausreisser": 2774,
  "anteil_scans_mit_gt": 0.9982149232416994,
  "weglaenge_m": {
    "gt_laser": 74.7948564513204,
    "icp_slam": 75.2442026462706,
    "radodometrie": 71.45996850485304
  },
  "dauer_s": 69.94664200000001
}
```

## APE (alle_gueltigen_gt)

| GT-Interpretation | Trajektorie | Ausrichtung | n | RMSE [m] | Mittel [m] | Median [m] | Max [m] | Gier-RMSE [°] | Gier-Max [°] |
|---|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | startpose | 2796 | 0.337 | 0.310 | 0.359 | 0.569 | 0.33 | 0.89 |
| laser | ICP-SLAM | se2 | 2796 | 0.092 | 0.079 | 0.070 | 0.364 | 0.38 | 1.12 |
| laser | Radodometrie | startpose | 2796 | 1.897 | 1.689 | 1.749 | 2.803 | 0.79 | 1.46 |
| laser | Radodometrie | se2 | 2796 | 0.223 | 0.196 | 0.216 | 0.445 | 2.51 | 4.04 |
| base_link | ICP-SLAM | startpose | 2796 | 0.356 | 0.330 | 0.338 | 0.629 | 0.33 | 0.89 |
| base_link | ICP-SLAM | se2 | 2796 | 0.163 | 0.149 | 0.134 | 0.407 | 0.32 | 1.02 |
| base_link | Radodometrie | startpose | 2796 | 1.893 | 1.697 | 1.668 | 2.927 | 0.79 | 1.46 |
| base_link | Radodometrie | se2 | 2796 | 0.217 | 0.201 | 0.217 | 0.488 | 2.41 | 3.94 |

## RPE (alle_gueltigen_gt)

| GT-Interpretation | Trajektorie | Δ [m] | Paare | Transl.-RMSE [m] | Transl.-Median [m] | Transl.-Max [m] | Rot.-RMSE [°] | Rot.-Median [°] | Rot.-Max [°] |
|---|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | 1 | 2760 | 0.050 | 0.025 | 0.346 | 0.24 | 0.13 | 1.02 |
| laser | ICP-SLAM | 5 | 2628 | 0.066 | 0.041 | 0.361 | 0.34 | 0.22 | 1.11 |
| laser | Radodometrie | 1 | 2760 | 0.070 | 0.051 | 0.327 | 0.41 | 0.12 | 1.57 |
| laser | Radodometrie | 5 | 2628 | 0.232 | 0.223 | 0.424 | 0.62 | 0.37 | 2.03 |
| base_link | ICP-SLAM | 1 | 2760 | 0.081 | 0.038 | 0.446 | 0.23 | 0.13 | 1.00 |
| base_link | ICP-SLAM | 5 | 2628 | 0.183 | 0.080 | 0.506 | 0.34 | 0.21 | 1.17 |
| base_link | Radodometrie | 1 | 2760 | 0.083 | 0.050 | 0.430 | 0.41 | 0.12 | 1.49 |
| base_link | Radodometrie | 5 | 2628 | 0.256 | 0.222 | 0.544 | 0.63 | 0.38 | 2.01 |

## APE (ohne_gt_ausreisser)

| GT-Interpretation | Trajektorie | Ausrichtung | n | RMSE [m] | Mittel [m] | Median [m] | Max [m] | Gier-RMSE [°] | Gier-Max [°] |
|---|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | startpose | 2774 | 0.336 | 0.309 | 0.350 | 0.528 | 0.33 | 0.89 |
| laser | ICP-SLAM | se2 | 2774 | 0.091 | 0.079 | 0.070 | 0.248 | 0.38 | 1.12 |
| laser | Radodometrie | startpose | 2774 | 1.892 | 1.683 | 1.734 | 2.803 | 0.78 | 1.46 |
| laser | Radodometrie | se2 | 2774 | 0.223 | 0.196 | 0.218 | 0.401 | 2.51 | 4.04 |
| base_link | ICP-SLAM | startpose | 2774 | 0.354 | 0.329 | 0.337 | 0.629 | 0.33 | 0.89 |
| base_link | ICP-SLAM | se2 | 2774 | 0.161 | 0.148 | 0.132 | 0.368 | 0.32 | 1.01 |
| base_link | Radodometrie | startpose | 2774 | 1.886 | 1.690 | 1.653 | 2.910 | 0.78 | 1.46 |
| base_link | Radodometrie | se2 | 2774 | 0.217 | 0.201 | 0.217 | 0.371 | 2.40 | 3.93 |

## RPE (ohne_gt_ausreisser)

| GT-Interpretation | Trajektorie | Δ [m] | Paare | Transl.-RMSE [m] | Transl.-Median [m] | Transl.-Max [m] | Rot.-RMSE [°] | Rot.-Median [°] | Rot.-Max [°] |
|---|---|---|---|---|---|---|---|---|---|
| laser | ICP-SLAM | 1 | 2738 | 0.047 | 0.025 | 0.296 | 0.23 | 0.13 | 0.96 |
| laser | ICP-SLAM | 5 | 2606 | 0.067 | 0.044 | 0.268 | 0.35 | 0.22 | 1.13 |
| laser | Radodometrie | 1 | 2738 | 0.065 | 0.051 | 0.283 | 0.42 | 0.12 | 1.57 |
| laser | Radodometrie | 5 | 2606 | 0.238 | 0.226 | 0.402 | 0.61 | 0.37 | 2.03 |
| base_link | ICP-SLAM | 1 | 2738 | 0.081 | 0.038 | 0.453 | 0.23 | 0.13 | 0.98 |
| base_link | ICP-SLAM | 5 | 2606 | 0.185 | 0.079 | 0.515 | 0.34 | 0.22 | 1.09 |
| base_link | Radodometrie | 1 | 2738 | 0.080 | 0.050 | 0.376 | 0.42 | 0.12 | 1.49 |
| base_link | Radodometrie | 5 | 2606 | 0.261 | 0.224 | 0.585 | 0.62 | 0.37 | 2.01 |

## Laufzeit und Speicher

```
{
  "A": {
    "schritte": 5602,
    "kartenaufbau_ms_summe": 755.913101,
    "scan_schritte_ms": {
      "mittel": 0.25973102499107464,
      "median": 0.0166,
      "p95": 1.7148,
      "max": 12.7508
    },
    "odometrie_schritte_ms_max": 0.0589,
    "keyframes": 62,
    "keyframe_schritte": [
      1,
      75,
      149,
      223,
      303,
      381,
      455,
      531,
      607,
      683,
      759,
      833,
      911,
      983,
      1057,
      1133,
      1209,
      1285,
      1367,
      1453,
      1545,
      1647,
      1747,
      1835,
      1927,
      2021,
      2107,
      2195,
      2283,
      2369,
      2451,
      2531,
      2613,
      2693,
      2771,
      2853,
      2937,
      3019,
      3105,
      3183,
      3267,
      3345,
      3431,
      3517,
      3605,
      3691,
      3779,
      3865,
      3953,
      4063,
      4599,
      4683,
      4757,
      4833,
      4951,
      5051,
      5147,
      5239,
      5329,
      5415,
      5495,
      5581
    ],
    "speicher_MiB": {
      "start": 42.88671875,
      "ende": 58.91015625,
      "max": 72.99609375
    },
    "gesamtdauer_s_inkl_visualisierung": 1827.919
  },
  "B": {
    "schritte": 5602,
    "kartenaufbau_ms_summe": 599.4419,
    "scan_schritte_ms": {
      "mittel": 0.2026745448054266,
      "median": 0.0159,
      "p95": 1.4513,
      "max": 5.8749
    },
    "odometrie_schritte_ms_max": 0.0992,
    "keyframes": 62,
    "keyframe_schritte": [
      1,
      75,
      149,
      223,
      303,
      381,
      455,
      531,
      607,
      683,
      759,
      833,
      911,
      983,
      1057,
      1133,
      1209,
      1285,
      1367,
      1453,
      1545,
      1647,
      1747,
      1835,
      1927,
      2021,
      2107,
      2195,
      2283,
      2369,
      2451,
      2531,
      2613,
      2693,
      2771,
      2853,
      2937,
      3019,
      3105,
      3183,
      3267,
      3345,
      3431,
      3517,
      3605,
      3691,
      3779,
      3865,
      3953,
      4063,
      4599,
      4683,
      4757,
      4833,
      4951,
      5051,
      5147,
      5239,
      5329,
      5415,
      5495,
      5581
    ],
    "speicher_MiB": {
      "start": 43.3203125,
      "ende": 113.69140625,
      "max": 130.140625
    },
    "gesamtdauer_s_inkl_visualisierung": 1737.123
  }
}
```

## Karten

- Punktkarte (A): {'punkte': 13738, 'grenzen_m': [21.583595, 51.119579, -62.171524, -3.646662]}
- Occupancy Grid (B): {'size_x': 1340, 'size_y': 1480, 'aufloesung_m': [0.05, 0.05], 'grenzen_m': [-10.0, 57.0, -64.0, 10.0], 'cells': 1983200, 'unobserved': 1850391, 'occupied_p_lt_0.5': 4432, 'free_p_gt_0.5': 128377}

## Strahlen ≥ 30 m

```
{
  "keyframes": 62,
  "gueltige_strahlen_in_keyframes": 41495,
  "strahlen_ab_30m_in_keyframes": 160,
  "anteil_in_keyframes": 0.003855886251355585,
  "keyframes_mit_strahl_ab_30m": 15,
  "max_distanz_in_keyframes_m": 38.558998107910156,
  "endpunkt_zellen_ab_30m": 122,
  "endpunkt_zellen_ausserhalb_grid": 0,
  "klassen_dieser_zellen_im_grid": {
    "belegt": 54,
    "frei": 63,
    "unbeobachtet": 5
  },
  "zum_vergleich_alle_scans": {
    "gueltige_strahlen": 1875983,
    "ab_30m": 6988
  },
  "hinweis": "Strahlen ≥ 30 m tragen im Grid Freiraum nur bis 30 m ein und keine belegte Zelle (COccupancyGridMap2D_insert.cpp); die Punktkarte enthält ihre Endpunkte."
}
```
