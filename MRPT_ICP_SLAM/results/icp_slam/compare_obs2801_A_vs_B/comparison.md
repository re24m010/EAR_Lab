# icp-slam-Vergleich A gegen B

- A: `results\icp_slam\obs2801_A_classic` (Konfiguration `config\icp_slam\obs2801_A_classic.ini`)
- B: `results\icp_slam\obs2801_B_classic_grid` (Konfiguration `config\icp_slam\obs2801_B_classic_grid.ini`)
- Ergebnis: **ALLE PRÜFUNGEN BESTANDEN**

| Prüfung | ok | Details |
|---|---|---|
| laeufe_vollstaendig | ja | {'a': 'beendet_nach_fensterschliessen', 'b': 'beendet_nach_fensterschliessen'} |
| gleiches_rawlog | ja | {'rawlog': 'results\\rawlog\\corridor1-3_obs2801\\corridor1-3_obs2801.rawlog'} |
| gleiches_icp_slam_programm | ja |  |
| konfigurationsdiff_wie_freigegeben | ja | {'geaendert': {'MappingApplication.logOutput_dir': ['results/icp_slam/obs2801_A_classic', 'results/icp_slam/obs2801_B_classic_grid'], 'MappingApplication.occupancyGrid_count': ['0', '1']}, 'hinzugefuegt': {'MappingApplication_occupancyGrid_00_creationOpts.max_x': '10', 'MappingApplication_occupancyGrid_00_creationOpts.max_y': '10', 'MappingApplication_occupancyGrid_00_creationOpts.min_x': '-10', 'MappingApplication_occupancyGrid_00_creationOpts.min_y': '-10', 'MappingApplication_occupancyGrid_00_creationOpts.resolution': '0.05', 'MappingApplication_occupancyGrid_00_insertOpts.considerInvalidRangesAsFreeSpace': '0', 'MappingApplication_occupancyGrid_00_insertOpts.maxDistanceInsertion': '30', 'MappingApplication_occupancyGrid_00_insertOpts.maxOccupancyUpdateCertainty': '0.54'}, 'entfernt': {}} |
| konfiguration_B_werte | ja | {'abweichend': {}} |
| konfiguration_A_matchAgainstTheGrid_0 | ja |  |
| log_estimated_path.txt_identisch | ja | {'schritte': [5602, 5602], 'gleiche_form': True, 'gleiche_schritte': True, 'max_abs_dx_m': 0.0, 'max_abs_dy_m': 0.0, 'max_positionsdifferenz_m': 0.0, 'max_abs_dgier_rad': 0.0} |
| log_odometry_path.txt_identisch | ja | {'schritte': [5602, 5602], 'gleiche_form': True, 'gleiche_schritte': True, 'max_abs_dx_m': 0.0, 'max_abs_dy_m': 0.0, 'max_positionsdifferenz_m': 0.0, 'max_abs_dgier_rad': 0.0} |
| punktkarte_identisch | ja | {'dateien_a': ['_finalmaps_.txt_mrpt__maps__CSimplePointsMap_00.txt'], 'dateien_b': ['_finalmaps_.txt_mrpt__maps__CSimplePointsMap_01.txt'], 'punkte': [13738, 13738]} |
| A_ohne_grid | ja |  |
| B_grid_aufloesung_0.05 | ja | {'png': '_finalmaps_.txt_mrpt__maps__COccupancyGridMap2D_00.png', 'size_x': 1340, 'size_y': 1480, 'grenzen_m': [-10.0, 57.0, -64.0, 10.0], 'aufloesung_x': 0.05, 'aufloesung_y': 0.05, 'cells': 1983200, 'unobserved': 1850391, 'occupied_p_lt_0.5': 4432, 'free_p_gt_0.5': 128377} |

## Kartenaufbauzeit je Schritt (log_times.txt, beschreibend)

| Lauf | Schritte | Summe [ms] | Mittel [ms] | Median [ms] | Max [ms] | Kartengröße Ende | Speicher [MiB] |
|---|---|---|---|---|---|---|---|
| A | 5602 | 755.9 | 0.13 | 0.01 | 12.75 | 62 | 58.91015625 |
| B | 5602 | 599.4 | 0.11 | 0.01 | 5.87 | 62 | 113.69140625 |
