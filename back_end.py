"""
back_end.py — Cœur de calcul du mini-projet 2 (Planification d'un réseau mobile GSM).

Contient :
  * lecture / validation / sauvegarde des paramètres (params.json)
  * bilan de liaison (MAPL), modèle log-distance, rayon de cellule R
  * distance de réutilisation D, rapport S/I (premier anneau, 6 interféreurs)
  * capacité : canaux par cellule, surface, abonnés et utilisateurs actifs par cellule
  * allocation des Nf canaux aux N groupes (contiguë ou entrelacée / round-robin)
  * génération d'une grille hexagonale (ex. 7x7) avec groupe + liste de canaux par cellule
  * études comparatives (motifs N, environnements urbain / sub-urbain / rural)

Aucune dépendance graphique ici : le module est testable seul (voir tests/).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. Paramètres
# ---------------------------------------------------------------------------

DEFAULT_PARAMS = {
    "P_BTS_dBm": 43,          # puissance d'émission BTS
    "P_MS_dBm": 23,           # puissance d'émission mobile
    "P_sens_dBm": -100,       # sensibilité du récepteur
    "Nf": 124,                # nombre total de canaux (GSM 900 : 124 porteuses)
    "f_port_MHz": 900,        # fréquence porteuse
    "N": 9,                   # motif cellulaire (taille du cluster)
    "SIR_min_dB": 17,         # seuil S/I exigé
    "Dst_ab": 20,             # densité d'abonnés (ab./km²)
    "T_act": 0.10,            # taux d'activité simultanée
    "Pathloss_exp": 3.5,      # exposant n du modèle log-distance
    "d0_km": 1,               # distance de référence
    "G_ant": 2,               # gain d'antenne forfaitaire (émission + réception)
    "PL_d0_dB": None,         # None -> calculé en espace libre (Friis) à d0
    "allocation": "round_robin",  # "round_robin" (entrelacée) ou "contiguous"
    "grid_rows": 7,
    "grid_cols": 7,
    "Zone_km2": 1000,         # surface de la zone à couvrir (pour le nombre de sites)
    "origin_lat": 36.8065,    # origine GPS fictive (Tunis) pour l'export
    "origin_lon": 10.1815,
}

# Exposants typiques par environnement (cours : ≈2 espace libre, 3 à 5 urbain, souvent 4)
ENVIRONMENTS = {
    "rural": 3.0,
    "sub-urbain": 3.5,
    "urbain": 4.0,
}

ALLOCATION_STRATEGIES = ("round_robin", "contiguous")


def load_params(path: str | Path = "params.json") -> dict:
    """Lit params.json et complète avec les valeurs par défaut manquantes."""
    path = Path(path)
    params = dict(DEFAULT_PARAMS)
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            params.update(json.load(f))
    validate_params(params)
    return params


def save_params(params: dict, path: str | Path = "params.json") -> None:
    """Sauvegarde les paramètres (après validation) dans un fichier JSON."""
    validate_params(params)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(params, f, indent=2, ensure_ascii=False)


def validate_params(p: dict) -> None:
    """Lève ValueError si un paramètre est incohérent."""
    if p["Nf"] <= 0 or int(p["Nf"]) != p["Nf"]:
        raise ValueError("Nf doit être un entier strictement positif")
    find_ij(int(p["N"]))  # lève une erreur si N n'est pas un motif hexagonal valide
    if p["N"] > p["Nf"]:
        raise ValueError("N ne peut pas dépasser Nf (au moins 1 canal par groupe)")
    if p["Pathloss_exp"] <= 0:
        raise ValueError("Pathloss_exp doit être > 0")
    if p["d0_km"] <= 0:
        raise ValueError("d0_km doit être > 0")
    if p["f_port_MHz"] <= 0:
        raise ValueError("f_port_MHz doit être > 0")
    if not 0 <= p["T_act"] <= 1:
        raise ValueError("T_act doit être compris entre 0 et 1")
    if p["Dst_ab"] < 0:
        raise ValueError("Dst_ab doit être >= 0")
    if p["allocation"] not in ALLOCATION_STRATEGIES:
        raise ValueError(f"allocation doit valoir {ALLOCATION_STRATEGIES}")
    if p["grid_rows"] < 1 or p["grid_cols"] < 1:
        raise ValueError("la grille doit compter au moins 1x1 cellule")


# ---------------------------------------------------------------------------
# 2. Bilan de liaison et rayon de cellule (§4.1)
# ---------------------------------------------------------------------------

def p_tx(p_bts_dbm: float, p_ms_dbm: float) -> float:
    """Puissance retenue : sens le plus défavorable = min(P_BTS, P_MS)."""
    return min(p_bts_dbm, p_ms_dbm)


def mapl(p_tx_dbm: float, p_sens_dbm: float, g_ant_db: float) -> float:
    """MAPL (dB) = P_TX - P_sens + G_ant."""
    return p_tx_dbm - p_sens_dbm + g_ant_db


def free_space_loss(d_km: float, f_mhz: float) -> float:
    """Affaiblissement en espace libre (Friis) : 32.44 + 20log10(d_km) + 20log10(f_MHz)."""
    return 32.44 + 20 * math.log10(d_km) + 20 * math.log10(f_mhz)


def pl_d0(params: dict) -> float:
    """PL(d0) : valeur fixée dans params.json, sinon espace libre à d0."""
    if params.get("PL_d0_dB") is not None:
        return float(params["PL_d0_dB"])
    return free_space_loss(params["d0_km"], params["f_port_MHz"])


def path_loss(d_km: float, pl_d0_db: float, d0_km: float, n: float) -> float:
    """Modèle log-distance : PL(d) = PL(d0) + 10 n log10(d/d0)."""
    return pl_d0_db + 10 * n * math.log10(d_km / d0_km)


def cell_radius(mapl_db: float, pl_d0_db: float, d0_km: float, n: float) -> float:
    """Résout PL(R) = MAPL : R = d0 * 10^((MAPL - PL(d0)) / (10 n))."""
    return d0_km * 10 ** ((mapl_db - pl_d0_db) / (10 * n))


# ---------------------------------------------------------------------------
# 3. Réutilisation et S/I (§4.2, §4.3)
# ---------------------------------------------------------------------------

def find_ij(N: int) -> tuple[int, int]:
    """Trouve (i, j) entiers, i >= j >= 0, tels que N = i² + i·j + j²."""
    if N < 1:
        raise ValueError("N doit être >= 1")
    for i in range(0, int(math.isqrt(N)) + 1):
        for j in range(0, i + 1):
            if i * i + i * j + j * j == N:
                return i, j
    raise ValueError(f"N = {N} n'est pas un motif hexagonal valide (N = i² + ij + j²)")


def valid_patterns(n_max: int = 30) -> list[int]:
    """Liste des motifs valides 1, 3, 4, 7, 9, 12, 13, ..."""
    out = []
    for N in range(1, n_max + 1):
        try:
            find_ij(N)
            out.append(N)
        except ValueError:
            pass
    return out


def reuse_ratio(N: int) -> float:
    """q = D/R = sqrt(3N)."""
    return math.sqrt(3 * N)


def reuse_distance(R_km: float, N: int) -> float:
    """D = R * sqrt(3N)."""
    return R_km * reuse_ratio(N)


def sir_linear(N: int, n: float, n_interferers: int = 6) -> float:
    """S/I = (1/6) (D/R)^n — premier anneau de 6 interféreurs."""
    return (reuse_ratio(N) ** n) / n_interferers


def sir_db(N: int, n: float, n_interferers: int = 6) -> float:
    """S/I (dB) = 10 n log10(D/R) - 10 log10(6)."""
    return 10 * n * math.log10(reuse_ratio(N)) - 10 * math.log10(n_interferers)


def sir_db_worst_case(N: int, n: float, n_interferers: int = 6) -> float:
    """Pire cas du cours : mobile en bord de cellule, interféreurs à D - R.
    C/I = (q - 1)^n / 6  ->  10 n log10(q - 1) - 10 log10(6)."""
    return 10 * n * math.log10(reuse_ratio(N) - 1) - 10 * math.log10(n_interferers)


def min_pattern_for_sir(sir_min_db: float, n: float, n_max: int = 50) -> int | None:
    """Plus petit motif valide N vérifiant S/I >= SIR_min."""
    for N in valid_patterns(n_max):
        if sir_db(N, n) >= sir_min_db:
            return N
    return None


# ---------------------------------------------------------------------------
# 4. Capacité (§4.4)
# ---------------------------------------------------------------------------

def channels_per_cell(Nf: int, N: int) -> float:
    """Nf / N (valeur théorique ; la répartition entière est dans allocate_channels)."""
    return Nf / N


def cell_surface(R_km: float) -> float:
    """Surface d'un hexagone de rayon R : (3√3/2) R²."""
    return 3 * math.sqrt(3) / 2 * R_km ** 2


def subscribers_per_cell(surface_km2: float, dst_ab: float) -> float:
    return surface_km2 * dst_ab


def max_radius_for_capacity(channels: float, dst_ab: float, t_act: float) -> float:
    """Rayon max pour que les actifs simultanés tiennent dans les canaux de la cellule :
    (3√3/2) R² · Dst_ab · T_act <= canaux  =>  R <= sqrt(canaux / ((3√3/2) Dst_ab T_act))."""
    if dst_ab * t_act == 0:
        return math.inf
    return math.sqrt(channels / (3 * math.sqrt(3) / 2 * dst_ab * t_act))


# ---------------------------------------------------------------------------
# 5. Allocation des fréquences (§4.5)
# ---------------------------------------------------------------------------

def allocate_channels(Nf: int, N: int, strategy: str = "round_robin") -> list[list[int]]:
    """Répartit les canaux 1..Nf sur N groupes.

    * contiguous  : blocs de numéros croissants ; les (Nf mod N) premiers groupes
                    reçoivent un canal de plus.
    * round_robin : canal k -> groupe (k-1) mod N (les restes tombent naturellement
                    sur les premiers groupes).
    Retourne une liste de N listes (groupe 1 = index 0).
    """
    if strategy not in ALLOCATION_STRATEGIES:
        raise ValueError(f"stratégie inconnue : {strategy}")
    groups: list[list[int]] = [[] for _ in range(N)]
    if strategy == "round_robin":
        for ch in range(1, Nf + 1):
            groups[(ch - 1) % N].append(ch)
    else:
        base, extra = divmod(Nf, N)
        ch = 1
        for g in range(N):
            size = base + (1 if g < extra else 0)
            groups[g] = list(range(ch, ch + size))
            ch += size
    return groups


def min_adjacent_gap(group: list[int]) -> int | None:
    """Écart minimal entre deux canaux d'un même groupe (1 = canaux adjacents)."""
    if len(group) < 2:
        return None
    s = sorted(group)
    return min(b - a for a, b in zip(s, s[1:]))


# ---------------------------------------------------------------------------
# 6. Grille hexagonale et affectation des groupes
# ---------------------------------------------------------------------------
# Hexagones "pointe en haut", coordonnées axiales (q, r).
# Centre : x = √3 R (q + r/2), y = 1.5 R r ; distance entre voisins = √3 R.
# Les cellules co-canal forment le réseau engendré par v1 = (i, j) et
# v2 = (-j, i + j) (v1 tourné de 60°) : |v1| = √3 R √N = D.

def offset_to_axial(col: int, row: int) -> tuple[int, int]:
    """Coordonnées 'offset' (lignes impaires décalées à droite) -> axiales."""
    q = col - (row - (row & 1)) // 2
    return q, row


def axial_to_xy(q: int, r: int, R: float = 1.0) -> tuple[float, float]:
    return math.sqrt(3) * R * (q + r / 2), 1.5 * R * r


class PatternLabeler:
    """Attribue un groupe 0..N-1 à toute cellule (q, r) pour un motif N = i² + ij + j².

    On réduit (q, r) modulo le réseau co-canal {a·v1 + b·v2} : deux cellules ont le
    même groupe si et seulement si leur différence est un vecteur du réseau, donc
    deux cellules co-canal sont toujours distantes d'au moins D = R√(3N).
    Fonctionne aussi pour les motifs non cycliques (ex. N = 9 = 3² + 0).
    """

    def __init__(self, N: int):
        self.N = N
        self.i, self.j = find_ij(N)
        self._index: dict[tuple[int, int], int] = {}
        # énumère les N représentants du parallélogramme fondamental
        reps = set()
        span = self.i + self.j + 1
        for q in range(-span, span + 1):
            for r in range(-span, span + 1):
                reps.add(self._reduce(q, r))
        if len(reps) != N:  # garde-fou mathématique
            raise RuntimeError(f"réduction incohérente pour N={N}: {len(reps)} classes")
        # ordonne les groupes en partant de la cellule (0,0) puis par anneau
        ordered = sorted(reps, key=lambda t: (abs(t[0]) + abs(t[1]) + abs(t[0] + t[1]), t[1], t[0]))
        self._index = {rep: k for k, rep in enumerate(ordered)}

    def _reduce(self, q: int, r: int) -> tuple[int, int]:
        i, j, N = self.i, self.j, self.N
        # (q, r) = a·(i, j) + b·(-j, i+j)  =>  a = ((i+j) q + j r)/N ; b = (-j q + i r)/N
        a = ((i + j) * q + j * r) // N
        b = (-j * q + i * r) // N
        return q - a * i + b * j, r - a * j - b * (i + j)

    def group(self, q: int, r: int) -> int:
        return self._index[self._reduce(q, r)]


def group_name(g: int) -> str:
    """0 -> 'A', 1 -> 'B', ... (au-delà de 26 : G27, G28...)."""
    return chr(ord("A") + g) if g < 26 else f"G{g + 1}"


def build_grid(rows: int, cols: int, N: int, groups_channels: list[list[int]],
               R_km: float = 1.0, origin_lat: float | None = None,
               origin_lon: float | None = None) -> list[dict]:
    """Génère la grille rows x cols ; chaque cellule porte son groupe et ses canaux.
    La grille est centrée sur (0, 0) pour que la cellule centrale serve de référence."""
    labeler = PatternLabeler(N)
    r0, c0 = rows // 2, cols // 2
    q_c, r_c = offset_to_axial(c0, r0)
    cells = []
    for row in range(rows):
        for col in range(cols):
            q, r = offset_to_axial(col, row)
            q, r = q - q_c, r - r_c
            # parité conservée car r0 est soustrait : on recalcule x,y depuis (q, r)
            x, y = axial_to_xy(q, r, R_km)
            g = labeler.group(q, r)
            cell = {
                "id": row * cols + col + 1,
                "row": row, "col": col, "q": q, "r": r,
                "x_km": x, "y_km": y,
                "group": g, "group_name": group_name(g),
                "channels": groups_channels[g],
            }
            if origin_lat is not None and origin_lon is not None:
                # projection locale équirectangulaire (GPS fictif)
                cell["lat"] = origin_lat + y / 110.574
                cell["lon"] = origin_lon + x / (111.320 * math.cos(math.radians(origin_lat)))
            cells.append(cell)
    return cells


def cochannel_ring(N: int) -> list[tuple[int, int]]:
    """Positions axiales des 6 cellules co-canal du premier anneau autour de (0, 0)."""
    i, j = find_ij(N)
    v1, v2 = (i, j), (-j, i + j)
    vs = [v1, v2, (v2[0] - v1[0], v2[1] - v1[1])]
    return vs + [(-a, -b) for a, b in vs]


def min_cochannel_distance(cells: list[dict]) -> float:
    """Distance minimale (km) entre deux cellules distinctes du même groupe."""
    best = math.inf
    for k, a in enumerate(cells):
        for b in cells[k + 1:]:
            if a["group"] == b["group"]:
                d = math.hypot(a["x_km"] - b["x_km"], a["y_km"] - b["y_km"])
                best = min(best, d)
    return best


# ---------------------------------------------------------------------------
# 7. Calcul complet d'un plan
# ---------------------------------------------------------------------------

def compute_plan(params: dict, with_grid: bool = True) -> dict:
    """Enchaîne tous les calculs pour un jeu de paramètres."""
    validate_params(params)
    N, n = int(params["N"]), params["Pathloss_exp"]
    ptx = p_tx(params["P_BTS_dBm"], params["P_MS_dBm"])
    m = mapl(ptx, params["P_sens_dBm"], params["G_ant"])
    pl0 = pl_d0(params)
    R = cell_radius(m, pl0, params["d0_km"], n)
    D = reuse_distance(R, N)
    sir = sir_db(N, n)
    ch = channels_per_cell(params["Nf"], N)
    groups = allocate_channels(int(params["Nf"]), N, params["allocation"])
    surf = cell_surface(R)
    subs = subscribers_per_cell(surf, params["Dst_ab"])
    active = subs * params["T_act"]
    min_ch = min(len(g) for g in groups)
    zone = params.get("Zone_km2")

    res = {
        "P_TX_dBm": ptx,
        "MAPL_dB": m,
        "PL_d0_dB": pl0,
        "R_km": R,
        "D_km": D,
        "D_over_R": reuse_ratio(N),
        "SIR_dB": sir,
        "SIR_ok": sir >= params["SIR_min_dB"],
        "SIR_margin_dB": sir - params["SIR_min_dB"],
        "N_min_for_SIR": min_pattern_for_sir(params["SIR_min_dB"], n),
        "channels_per_cell": ch,
        "channels_per_group": [len(g) for g in groups],
        "groups": groups,
        "Surface_cellule_km2": surf,
        "Abonnes_cellule": subs,
        "Actifs_cellule": active,
        "capacity_ok": active <= min_ch,
        "capacity_ratio": active / min_ch if min_ch else math.inf,
        "R_max_capacity_km": max_radius_for_capacity(min_ch, params["Dst_ab"], params["T_act"]),
        "Dst_ab_max": min_ch / (surf * params["T_act"]) if surf * params["T_act"] else math.inf,
        "sites_needed": math.ceil(zone / surf) if zone else None,
    }
    if with_grid:
        cells = build_grid(int(params["grid_rows"]), int(params["grid_cols"]), N, groups, R,
                           params.get("origin_lat"), params.get("origin_lon"))
        res["cells"] = cells
        res["min_cochannel_distance_km"] = min_cochannel_distance(cells)
    return res


# ---------------------------------------------------------------------------
# 8. Études comparatives (options d'amélioration §6)
# ---------------------------------------------------------------------------

def compare_patterns(params: dict, Ns=(3, 4, 7, 9, 12)) -> list[dict]:
    rows = []
    for N in Ns:
        p = dict(params, N=N)
        r = compute_plan(p, with_grid=False)
        rows.append({"N": N, "R_km": r["R_km"], "D_km": r["D_km"], "SIR_dB": r["SIR_dB"],
                     "SIR_ok": r["SIR_ok"],
                     "SIR_pire_cas_dB": sir_db_worst_case(N, params["Pathloss_exp"]),
                     "channels_per_cell": r["channels_per_cell"],
                     "Abonnes_cellule": r["Abonnes_cellule"], "Actifs_cellule": r["Actifs_cellule"],
                     "capacity_ok": r["capacity_ok"]})
    return rows


def compare_environments(params: dict, envs: dict | None = None) -> list[dict]:
    envs = envs or ENVIRONMENTS
    rows = []
    for name, n in envs.items():
        p = dict(params, Pathloss_exp=n)
        r = compute_plan(p, with_grid=False)
        rows.append({"environnement": name, "n": n, "R_km": r["R_km"], "D_km": r["D_km"],
                     "SIR_dB": r["SIR_dB"], "SIR_ok": r["SIR_ok"],
                     "N_min_for_SIR": r["N_min_for_SIR"],
                     "Surface_cellule_km2": r["Surface_cellule_km2"],
                     "Abonnes_cellule": r["Abonnes_cellule"], "Actifs_cellule": r["Actifs_cellule"],
                     "sites_needed": r["sites_needed"], "R_max_capacity_km": r["R_max_capacity_km"]})
    return rows


def solution_scenarios(params: dict, ts_per_carrier: int = 8, signalling_ts: int = 2) -> list[dict]:
    """Pistes de correction quand la capacité (ou le S/I) n'est pas respectée.

    1. Lecture littérale de l'énoncé : 1 canal = 1 utilisateur actif.
    2. GSM réel : chaque porteuse porte 8 time-slots (TDMA) ; on retire `signalling_ts`
       TS par cellule pour la signalisation (BCCH/SDCCH).
    3. Sectorisation 120° (TDMA conservé) : 2 interféreurs co-canal au lieu de 6,
       ce qui permet un motif plus serré (N = 7 sites × 3 secteurs = 21 groupes).
    Pour chaque cas : rayon imposé par la capacité, rayon final = min(couverture, capacité),
    nombre de sites pour couvrir Zone_km2.
    """
    base = compute_plan(params, with_grid=False)
    zone = params.get("Zone_km2") or 0
    out = []

    def _row(name, N, n_interf, users_per_cell, cells_per_site, sir):
        r_cap = max_radius_for_capacity(users_per_cell, params["Dst_ab"], params["T_act"])
        r_fin = min(base["R_km"], r_cap)
        cells = math.ceil(zone / cell_surface(r_fin)) if zone else None
        out.append({"scenario": name, "N_groupes": N, "interferers": n_interf,
                    "SIR_dB": sir, "SIR_ok": sir >= params["SIR_min_dB"],
                    "users_per_cell": users_per_cell,
                    "R_couverture_km": base["R_km"], "R_capacite_km": r_cap,
                    "R_retenu_km": r_fin, "cellules": cells,
                    "sites": math.ceil(cells / cells_per_site) if cells else None})

    N = int(params["N"])
    n = params["Pathloss_exp"]
    min_ch = min(len(g) for g in allocate_channels(int(params["Nf"]), N))
    _row(f"1 canal = 1 utilisateur (N={N})", N, 6, min_ch, 1, sir_db(N, n))
    _row(f"TDMA 8 TS/porteuse (N={N})", N, 6, min_ch * ts_per_carrier - signalling_ts, 1, sir_db(N, n))
    # sectorisation : motif 7/21 -> 21 groupes ; D/R calculé sur le motif de sites (7)
    groups_sec = 21
    carriers_sec = int(params["Nf"]) // groups_sec
    _row("Sectorisation 3x120° + TDMA (7/21)", groups_sec, 2,
         carriers_sec * ts_per_carrier - signalling_ts, 3, sir_db(7, n, n_interferers=2))
    return out


def density_sweep(params: dict, densities=(1, 2, 5, 10, 20, 50, 100, 200)) -> list[dict]:
    """Impact de la densité d'abonnés sur les canaux nécessaires par cellule."""
    rows = []
    base = compute_plan(params, with_grid=False)
    available = min(base["channels_per_group"])
    for d in densities:
        actifs = base["Surface_cellule_km2"] * d * params["T_act"]
        rows.append({"Dst_ab": d, "Actifs_cellule": actifs,
                     "canaux_necessaires": math.ceil(actifs),
                     "canaux_disponibles": available,
                     "ok": actifs <= available,
                     "R_max_capacity_km": max_radius_for_capacity(available, d, params["T_act"])})
    return rows
