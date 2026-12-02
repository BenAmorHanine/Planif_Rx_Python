"""
main.py — Exécution en ligne de commande : calcule le plan et exporte tous les résultats.

Usage :
    python main.py                      # utilise params.json, exporte dans outputs/
    python main.py --params autre.json --out resultats/
    python main.py --N 7 --allocation contiguous   # surcharge ponctuelle d'un paramètre
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import back_end as be
import visualisation as vz

HERE = Path(__file__).resolve().parent


def print_results(params: dict, res: dict) -> None:
    N = params["N"]
    print("=" * 64)
    print(f" PLAN GSM — motif N = {N}, n = {params['Pathloss_exp']}, f = {params['f_port_MHz']} MHz")
    print("=" * 64)
    print(f" P_TX (sens défavorable) : {res['P_TX_dBm']:.1f} dBm")
    print(f" MAPL                    : {res['MAPL_dB']:.2f} dB")
    print(f" PL(d0)                  : {res['PL_d0_dB']:.2f} dB")
    print(f" Rayon de cellule R      : {res['R_km']:.3f} km")
    print(f" Distance réutilisation D: {res['D_km']:.3f} km  (D/R = {res['D_over_R']:.3f})")
    print(f" S/I                     : {res['SIR_dB']:.2f} dB  -> "
          f"{'OK' if res['SIR_ok'] else 'NON RESPECTÉ'} (seuil {params['SIR_min_dB']} dB)")
    print(f" N minimal pour le seuil : {res['N_min_for_SIR']}")
    print(f" Canaux par cellule      : {res['channels_per_cell']:.2f}  "
          f"(groupes : {res['channels_per_group']})")
    print(f" Surface cellule         : {res['Surface_cellule_km2']:.2f} km²")
    print(f" Abonnés par cellule     : {res['Abonnes_cellule']:.0f}")
    print(f" Actifs simultanés       : {res['Actifs_cellule']:.1f}  -> capacité "
          f"{'OK' if res['capacity_ok'] else 'INSUFFISANTE'} (x{res['capacity_ratio']:.1f})")
    print(f" R max (capacité)        : {res['R_max_capacity_km']:.3f} km")
    print(f" Sites pour {params['Zone_km2']} km²     : {res['sites_needed']}")
    if "cells" in res:
        print(f" Distance co-canal min. mesurée sur la grille : "
              f"{res['min_cochannel_distance_km']:.3f} km (>= D attendu)")


def write_csv(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.3f}" if isinstance(v, float) else v) for k, v in r.items()})


def export_cells(res: dict, path_csv: Path, path_json: Path) -> None:
    rows = []
    for c in res["cells"]:
        rows.append({"cellule": c["id"], "ligne": c["row"], "colonne": c["col"],
                     "x_km": round(c["x_km"], 3), "y_km": round(c["y_km"], 3),
                     "lat": round(c.get("lat", 0), 6), "lon": round(c.get("lon", 0), 6),
                     "groupe": c["group_name"], "nb_canaux": len(c["channels"]),
                     "canaux": " ".join(map(str, c["channels"]))})
    write_csv(rows, path_csv)
    with open(path_json, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, ensure_ascii=False)


def markdown_table(rows: list[dict], cols: list[tuple[str, str, str]]) -> str:
    head = "| " + " | ".join(c[1] for c in cols) + " |"
    sep = "|" + "|".join("---" for _ in cols) + "|"
    body = []
    for r in rows:
        body.append("| " + " | ".join(fmt.format(r[k]) if fmt else str(r[k])
                                      for k, _, fmt in cols) + " |")
    return "\n".join([head, sep] + body)


def run(params: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)

    # 1) plan principal (motif de params.json)
    res = be.compute_plan(params)
    print_results(params, res)
    vz.plot_plan(params, res, str(out / f"plan_N{params['N']}_{params['grid_rows']}x{params['grid_cols']}.png"))
    export_cells(res, out / f"cellules_N{params['N']}.csv", out / f"cellules_N{params['N']}.json")
    vz.plot_allocation(res["groups"], params["allocation"], str(out / f"allocation_{params['allocation']}_N{params['N']}.png"))
    other = "contiguous" if params["allocation"] == "round_robin" else "round_robin"
    vz.plot_allocation(be.allocate_channels(params["Nf"], params["N"], other), other,
                       str(out / f"allocation_{other}_N{params['N']}.png"))

    # 2) cartes pour N = 3, 7, 9 (tableau demandé dans la présentation)
    for N in (3, 7, 9):
        p = dict(params, N=N)
        vz.plot_plan(p, be.compute_plan(p), str(out / f"plan_N{N}_{p['grid_rows']}x{p['grid_cols']}.png"))

    # 3) tableaux comparatifs
    cmp_rows = be.compare_patterns(params, Ns=(3, 4, 7, 9, 12))
    write_csv(cmp_rows, out / "comparaison_motifs.csv")
    vz.plot_sir_vs_pattern(cmp_rows, params["SIR_min_dB"], str(out / "sir_vs_motif.png"),
                           params["Pathloss_exp"])

    env_rows = be.compare_environments(params)
    write_csv(env_rows, out / "comparaison_environnements.csv")
    vz.plot_environments(env_rows, str(out / "environnements.png"))

    dens_rows = be.density_sweep(params)
    write_csv(dens_rows, out / "impact_densite.csv")
    vz.plot_density(dens_rows, str(out / "impact_densite.png"))

    sol_rows = be.solution_scenarios(params)
    write_csv(sol_rows, out / "scenarios_solutions.csv")

    # 4) synthèse markdown (copier-coller dans le rapport / les slides)
    md = ["# Résultats — Mini-projet 2", "",
          f"Paramètres : `{json.dumps(params, ensure_ascii=False)}`", "",
          "## Tableau comparatif (N = 3, 4, 7, 9, 12)", "",
          markdown_table(cmp_rows, [("N", "Motif (N)", ""), ("R_km", "R (km)", "{:.2f}"),
                                    ("D_km", "D (km)", "{:.2f}"), ("SIR_dB", "SIR (dB)", "{:.2f}"),
                                    ("SIR_ok", "SIR ≥ seuil", ""),
                                    ("channels_per_cell", "Canaux / cellule", "{:.2f}"),
                                    ("Abonnes_cellule", "Abonnés / cellule", "{:.0f}"),
                                    ("Actifs_cellule", "Actifs / cellule", "{:.0f}")]),
          "", "## Environnements (motif N = %d)" % params["N"], "",
          markdown_table(env_rows, [("environnement", "Environnement", ""), ("n", "n", ""),
                                    ("R_km", "R (km)", "{:.2f}"), ("SIR_dB", "SIR (dB)", "{:.2f}"),
                                    ("N_min_for_SIR", "N min (SIR)", ""),
                                    ("Surface_cellule_km2", "Surface (km²)", "{:.1f}"),
                                    ("Abonnes_cellule", "Abonnés/cellule", "{:.0f}"),
                                    ("sites_needed", f"Sites ({params['Zone_km2']} km²)", ""),
                                    ("R_max_capacity_km", "R max capacité (km)", "{:.2f}")]),
          "", "## Impact de la densité (R fixé)", "",
          markdown_table(dens_rows, [("Dst_ab", "Densité (ab/km²)", ""),
                                     ("Actifs_cellule", "Actifs / cellule", "{:.1f}"),
                                     ("canaux_disponibles", "Canaux dispo", ""),
                                     ("ok", "OK ?", ""),
                                     ("R_max_capacity_km", "R max capacité (km)", "{:.2f}")]),
          "", f"## Scénarios de correction (zone de {params['Zone_km2']} km²)", "",
          markdown_table(sol_rows, [("scenario", "Scénario", ""), ("SIR_dB", "SIR (dB)", "{:.2f}"),
                                    ("SIR_ok", "SIR OK", ""),
                                    ("users_per_cell", "Utilisateurs max / cellule", ""),
                                    ("R_capacite_km", "R capacité (km)", "{:.2f}"),
                                    ("R_retenu_km", "R retenu (km)", "{:.2f}"),
                                    ("cellules", "Cellules", ""), ("sites", "Sites", "")])]
    (out / "resultats.md").write_text("\n".join(md), encoding="utf-8")
    print(f"\nFichiers exportés dans : {out}")


def main() -> None:
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # accents corrects dans la console Windows
    ap =argparse.ArgumentParser(description="Outil de planification GSM (mini-projet 2)")
    ap.add_argument("--params", default=str(HERE / "params.json"))
    ap.add_argument("--out", default=str(HERE / "outputs"))
    ap.add_argument("--N", type=int)
    ap.add_argument("--n", type=float, help="exposant d'affaiblissement")
    ap.add_argument("--allocation", choices=be.ALLOCATION_STRATEGIES)
    a = ap.parse_args()
    params = be.load_params(a.params)
    if a.N is not None:
        params["N"] = a.N
    if a.n is not None:
        params["Pathloss_exp"] = a.n
    if a.allocation:
        params["allocation"] = a.allocation
    be.validate_params(params)
    run(params, Path(a.out))


if __name__ == "__main__":
    main()
