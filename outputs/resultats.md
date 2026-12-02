# Résultats — Mini-projet 2

Paramètres : `{"P_BTS_dBm": 43, "P_MS_dBm": 23, "P_sens_dBm": -100, "Nf": 124, "f_port_MHz": 900, "N": 9, "SIR_min_dB": 17, "Dst_ab": 20, "T_act": 0.1, "Pathloss_exp": 3.5, "d0_km": 1, "G_ant": 2, "PL_d0_dB": null, "allocation": "round_robin", "grid_rows": 7, "grid_cols": 7, "Zone_km2": 1000, "origin_lat": 36.8065, "origin_lon": 10.1815}`

## Tableau comparatif (N = 3, 4, 7, 9, 12)

| Motif (N) | R (km) | D (km) | SIR (dB) | SIR ≥ seuil | Canaux / cellule | Abonnés / cellule | Actifs / cellule |
|---|---|---|---|---|---|---|---|
| 3 | 9.05 | 27.14 | 8.92 | False | 41.33 | 4252 | 425 |
| 4 | 9.05 | 31.33 | 11.10 | False | 31.00 | 4252 | 425 |
| 7 | 9.05 | 41.45 | 15.36 | False | 17.71 | 4252 | 425 |
| 9 | 9.05 | 47.00 | 17.27 | True | 13.78 | 4252 | 425 |
| 12 | 9.05 | 54.27 | 19.45 | True | 10.33 | 4252 | 425 |

## Environnements (motif N = 9)

| Environnement | n | R (km) | SIR (dB) | N min (SIR) | Surface (km²) | Abonnés/cellule | Sites (1000 km²) | R max capacité (km) |
|---|---|---|---|---|---|---|---|---|
| rural | 3.0 | 13.06 | 13.69 | 16 | 442.9 | 8858 | 3 | 1.58 |
| sub-urbain | 3.5 | 9.05 | 17.27 | 9 | 212.6 | 4252 | 5 | 1.58 |
| urbain | 4.0 | 6.87 | 20.85 | 7 | 122.6 | 2452 | 9 | 1.58 |

## Impact de la densité (R fixé)

| Densité (ab/km²) | Actifs / cellule | Canaux dispo | OK ? | R max capacité (km) |
|---|---|---|---|---|
| 1 | 21.3 | 13 | False | 7.07 |
| 2 | 42.5 | 13 | False | 5.00 |
| 5 | 106.3 | 13 | False | 3.16 |
| 10 | 212.6 | 13 | False | 2.24 |
| 20 | 425.2 | 13 | False | 1.58 |
| 50 | 1062.9 | 13 | False | 1.00 |
| 100 | 2125.8 | 13 | False | 0.71 |
| 200 | 4251.6 | 13 | False | 0.50 |

## Scénarios de correction (zone de 1000 km²)

| Scénario | SIR (dB) | SIR OK | Utilisateurs max / cellule | R capacité (km) | R retenu (km) | Cellules | Sites |
|---|---|---|---|---|---|---|---|
| 1 canal = 1 utilisateur (N=9) | 17.27 | True | 13 | 1.58 | 1.58 | 154 | 154 |
| TDMA 8 TS/porteuse (N=9) | 17.27 | True | 102 | 4.43 | 4.43 | 20 | 20 |
| Sectorisation 3x120° + TDMA (7/21) | 20.13 | True | 38 | 2.70 | 2.70 | 53 | 18 |