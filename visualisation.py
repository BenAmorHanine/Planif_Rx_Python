"""
visualisation.py — Figures du mini-projet 2 (carte hexagonale + graphiques comparatifs).

Couleurs : palette catégorielle fixe (8 teintes, ordre constant). Au-delà de 8 groupes,
les teintes sont réutilisées en version éclaircie ; l'identité du groupe reste toujours
lisible grâce à la lettre écrite dans chaque cellule (jamais la couleur seule).
"""
from __future__ import annotations

import math

import matplotlib
matplotlib.use("Agg")  # rendu sans écran (le front-end Tk réimporte son propre backend)
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Patch, RegularPolygon

import back_end as be

PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600",
           "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXT = "#1f1f1f"
TEXT_2 = "#6b6b6b"
GRID = "#e4e4e4"
OK_COLOR = "#008a17"
KO_COLOR = "#d42a2b"


def _mix_white(hex_color: str, t: float) -> str:
    """Mélange une couleur avec du blanc (t = 0 : couleur pure, t = 1 : blanc)."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[k:k + 2], 16) for k in (0, 2, 4))
    r, g, b = (round(c + (255 - c) * t) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def group_color(g: int) -> str:
    base = PALETTE[g % len(PALETTE)]
    tint = 0.35 if g < len(PALETTE) else 0.70   # 2e passage : teinte plus claire
    return _mix_white(base, tint)


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT_2)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------------------
# Carte hexagonale
# ---------------------------------------------------------------------------

def draw_plan(ax, params: dict, res: dict, show_cochannel: bool = True,
              show_channels: bool = True) -> None:
    """Dessine le plan cellulaire sur un axe matplotlib existant."""
    R = res["R_km"]
    N = int(params["N"])
    cells = res["cells"]
    for c in cells:
        g = c["group"]
        hexagon = RegularPolygon((c["x_km"], c["y_km"]), numVertices=6, radius=R,
                                 orientation=0, facecolor=group_color(g),
                                 edgecolor="white", linewidth=2)
        ax.add_patch(hexagon)
        ax.text(c["x_km"], c["y_km"] + 0.18 * R, c["group_name"], ha="center", va="center",
                fontsize=11 if len(cells) <= 64 else 8, fontweight="bold", color=TEXT)
        if show_channels:
            ax.text(c["x_km"], c["y_km"] - 0.30 * R, f"{len(c['channels'])} can.",
                    ha="center", va="center", fontsize=7, color=TEXT_2)

    # cellule de référence (centre) + 6 co-canal du premier anneau + cercle de rayon D
    if show_cochannel:
        ring = {(q, r) for q, r in be.cochannel_ring(N)}
        for c in cells:
            if (c["q"], c["r"]) == (0, 0):
                ax.add_patch(RegularPolygon((0, 0), 6, radius=R * 0.97, orientation=0,
                                            fill=False, edgecolor=TEXT, linewidth=2.5))
            elif (c["q"], c["r"]) in ring:
                ax.add_patch(RegularPolygon((c["x_km"], c["y_km"]), 6, radius=R * 0.97,
                                            orientation=0, fill=False, edgecolor=TEXT,
                                            linewidth=1.5, linestyle="--"))
        ax.add_patch(Circle((0, 0), res["D_km"], fill=False, edgecolor=TEXT_2,
                            linewidth=1, linestyle=":"))

    xs = [c["x_km"] for c in cells]
    ys = [c["y_km"] for c in cells]
    ax.set_xlim(min(xs) - 1.2 * R, max(xs) + 1.2 * R)
    ax.set_ylim(min(ys) - 1.3 * R, max(ys) + 1.3 * R)
    ax.set_aspect("equal")
    ax.set_xlabel("x (km)", color=TEXT_2)
    ax.set_ylabel("y (km)", color=TEXT_2)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.tick_params(colors=TEXT_2)


def _legend_label(g: int, channels: list[int], max_items: int = 8) -> str:
    shown = ", ".join(map(str, channels[:max_items]))
    more = ", …" if len(channels) > max_items else ""
    return f"{be.group_name(g)} ({len(channels)} can.) : {shown}{more}"


def plot_plan(params: dict, res: dict, path: str | None = None, dpi: int = 200,
              show_title: bool = True):
    """Figure complète légendée : carte + légende des groupes + encadré des résultats."""
    fig = plt.figure(figsize=(15, 9))
    ax = fig.add_axes([0.04, 0.07, 0.56, 0.84])
    draw_plan(ax, params, res)
    N = int(params["N"])
    strat = "entrelacée (round-robin)" if params["allocation"] == "round_robin" else "contiguë"
    if show_title:
        ax.set_title(f"Plan cellulaire GSM — motif N = {N}, grille "
                 f"{params['grid_rows']}×{params['grid_cols']}, allocation {strat}",
                     color=TEXT, fontsize=13, loc="left", pad=12)

    handles = [Patch(facecolor=group_color(g), edgecolor="#bbbbbb",
                     label=_legend_label(g, res["groups"][g])) for g in range(N)]
    handles += [
        Patch(facecolor="white", edgecolor=TEXT, linewidth=2.5, label="Cellule de référence"),
        Patch(facecolor="white", edgecolor=TEXT, linestyle="--", label="6 cellules co-canal (1er anneau)"),
        Patch(facecolor="white", edgecolor=TEXT_2, linestyle=":", label=f"Cercle de rayon D = {res['D_km']:.2f} km"),
    ]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.62, 0.92), frameon=False,
               fontsize=9, title="Groupes de fréquences → canaux", title_fontsize=10,
               alignment="left")

    ok = "OK" if res["SIR_ok"] else "NON RESPECTÉ"
    cap = "OK" if res["capacity_ok"] else "INSUFFISANTE"
    txt = (
        f"P_TX = {res['P_TX_dBm']:.0f} dBm   MAPL = {res['MAPL_dB']:.1f} dB   PL(d0) = {res['PL_d0_dB']:.2f} dB\n"
        f"n = {params['Pathloss_exp']}   R = {res['R_km']:.2f} km   D = {res['D_km']:.2f} km (D/R = {res['D_over_R']:.2f})\n"
        f"S/I = {res['SIR_dB']:.2f} dB  (seuil {params['SIR_min_dB']} dB → {ok})\n"
        f"Canaux / cellule = {params['Nf']}/{N} = {res['channels_per_cell']:.2f}  "
        f"(min {min(res['channels_per_group'])}, max {max(res['channels_per_group'])})\n"
        f"Surface = {res['Surface_cellule_km2']:.1f} km²   Abonnés/cellule = {res['Abonnes_cellule']:.0f}\n"
        f"Actifs simultanés = {res['Actifs_cellule']:.0f}  → capacité {cap}"
    )
    fig.text(0.62, 0.06, txt, fontsize=9.5, family="monospace", color=TEXT, va="bottom",
             bbox=dict(boxstyle="round,pad=0.6", facecolor="#f6f6f6", edgecolor=GRID))
    if path:
        fig.savefig(path, dpi=dpi, facecolor="white")
        plt.close(fig)
    return fig


# ---------------------------------------------------------------------------
# Graphiques comparatifs
# ---------------------------------------------------------------------------

def plot_sir_vs_pattern(rows: list[dict], sir_min: float, path: str, n: float):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    xs = [str(r["N"]) for r in rows]
    vals = [r["SIR_dB"] for r in rows]
    colors = [OK_COLOR if r["SIR_ok"] else KO_COLOR for r in rows]
    bars = ax.bar(xs, vals, color=colors, width=0.55)
    ax.axhline(sir_min, color=TEXT, linestyle="--", linewidth=1.2)
    ax.text(-0.4, sir_min + 0.5, f"Seuil S/I min = {sir_min} dB", ha="left",
            color=TEXT, fontsize=9)
    for b, r in zip(bars, rows):
        lab = "✓ OK" if r["SIR_ok"] else "✗ KO"
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() / 2,
                f"{r['SIR_dB']:.1f} dB\n{lab}", ha="center", va="center", fontsize=10,
                color="white", fontweight="bold")
    ax.set_xlabel("Motif cellulaire N", color=TEXT_2)
    ax.set_ylabel("S/I (dB)", color=TEXT_2)
    ax.set_title(f"S/I obtenu selon le motif (n = {n})", loc="left", color=TEXT)
    ax.set_ylim(0, max(vals + [sir_min]) * 1.25)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


def plot_environments(rows: list[dict], path: str):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    names = [f"{r['environnement']}\n(n = {r['n']})" for r in rows]
    for ax, key, title, fmt in (
        (axes[0], "R_km", "Rayon de cellule R (km)", "{:.2f} km"),
        (axes[1], "sites_needed", "Sites nécessaires pour la zone", "{:d}"),
    ):
        vals = [r[key] for r in rows]
        bars = ax.bar(names, vals, color=PALETTE[0], width=0.55)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), fmt.format(v),
                    ha="center", va="bottom", fontsize=9, color=TEXT)
        ax.set_title(title, loc="left", color=TEXT)
        _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


def plot_density(rows: list[dict], path: str):
    fig, ax = plt.subplots(figsize=(8, 4.8))
    xs = [r["Dst_ab"] for r in rows]
    need = [r["Actifs_cellule"] for r in rows]
    avail = rows[0]["canaux_disponibles"]
    ax.plot(xs, need, color=PALETTE[0], linewidth=2, marker="o", markersize=7,
            label="Utilisateurs actifs / cellule (= canaux nécessaires)")
    ax.axhline(avail, color=TEXT, linestyle="--", linewidth=1.2,
               label=f"Canaux disponibles / cellule = {avail}")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Densité d'abonnés (ab./km²)", color=TEXT_2)
    ax.set_ylabel("Canaux", color=TEXT_2)
    ax.set_title("Impact de la densité d'abonnés (R fixé)", loc="left", color=TEXT)
    ax.legend(frameon=False, fontsize=9)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)


def plot_allocation(groups: list[list[int]], strategy: str, path: str,
                    figsize: tuple | None = None, show_title: bool = True):
    """Visualise quel canal appartient à quel groupe (matrice groupes × canaux)."""
    N = len(groups)
    Nf = sum(len(g) for g in groups)
    fig, ax = plt.subplots(figsize=figsize or (12, 0.45 * N + 1.4))
    for gi, chans in enumerate(groups):
        for ch in chans:
            ax.add_patch(plt.Rectangle((ch - 0.5, gi - 0.4), 1, 0.8,
                                       facecolor=_mix_white(PALETTE[gi % 8], 0 if gi < 8 else 0.45),
                                       edgecolor="white", linewidth=0.5))
    ax.set_xlim(0.5, Nf + 0.5)
    ax.set_ylim(N - 0.5, -0.5)
    ax.set_yticks(range(N))
    ax.set_yticklabels([f"{be.group_name(g)} ({len(groups[g])})" for g in range(N)])
    ax.set_xlabel("Numéro de canal", color=TEXT_2)
    label = "entrelacée (round-robin)" if strategy == "round_robin" else "contiguë"
    if show_title:
        ax.set_title(f"Allocation {label} de {Nf} canaux sur {N} groupes", loc="left", color=TEXT)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(colors=TEXT_2)
    fig.tight_layout()
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)
