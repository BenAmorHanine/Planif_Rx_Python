"""
front_end.py — Interface graphique (Tkinter + Matplotlib) du mini-projet 2.

  * charge params.json, affiche chaque paramètre dans un champ modifiable
  * bouton « Calculer » : R, D, S/I, canaux/cellule, abonnés/cellule + carte hexagonale
  * bouton « Sauvegarder » : réécrit params.json (ou « Enregistrer sous… »)
  * bouton « Exporter PNG » : figure légendée du plan (grille 7×7 par défaut)
  * clic sur une cellule de la carte : affiche son groupe et la liste exacte de ses canaux

Lancement :  python front_end.py
"""
from __future__ import annotations

import json
import math
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

import back_end as be
import visualisation as vz

HERE = Path(__file__).resolve().parent

# (clé JSON, libellé, type)
FIELDS = [
    ("P_BTS_dBm", "Puissance BTS (dBm)", float),
    ("P_MS_dBm", "Puissance mobile (dBm)", float),
    ("P_sens_dBm", "Sensibilité récepteur (dBm)", float),
    ("G_ant", "Gain d'antenne forfaitaire (dB)", float),
    ("Nf", "Nombre total de canaux Nf", int),
    ("f_port_MHz", "Fréquence porteuse (MHz)", float),
    ("N", "Motif cellulaire N", int),
    ("SIR_min_dB", "S/I minimal (dB)", float),
    ("Dst_ab", "Densité d'abonnés (ab./km²)", float),
    ("T_act", "Taux d'activité (0–1)", float),
    ("Pathloss_exp", "Exposant d'affaiblissement n", float),
    ("d0_km", "Distance de référence d0 (km)", float),
    ("PL_d0_dB", "PL(d0) (dB, vide = espace libre)", float),
    ("grid_rows", "Grille : lignes", int),
    ("grid_cols", "Grille : colonnes", int),
    ("Zone_km2", "Zone à couvrir (km²)", float),
]


class App(tk.Tk):
    def __init__(self, params_path: Path):
        super().__init__()
        self.title("Planification GSM — Mini-projet 2")
        self.geometry("1280x760")
        try:
            self.state("zoomed")  # plein écran sous Windows (adapté à toute taille d'écran)
        except tk.TclError:
            pass
        self.params_path = params_path
        self.params = be.load_params(params_path)
        self.res = None
        self.vars: dict[str, tk.StringVar] = {}
        self._build()
        self.compute()

    # ----------------------------------------------------------- interface
    def _build(self):
        left = ttk.Frame(self, padding=8)
        left.pack(side=tk.LEFT, fill=tk.Y)

        ttk.Label(left, text="Paramètres (params.json)", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        form = ttk.Frame(left)
        form.pack(fill=tk.X, pady=4)
        for row, (key, label, _) in enumerate(FIELDS):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=1)
            v = tk.StringVar(value="" if self.params.get(key) is None else str(self.params[key]))
            self.vars[key] = v
            ttk.Entry(form, textvariable=v, width=12).grid(row=row, column=1, padx=4, pady=1)

        r = len(FIELDS)
        ttk.Label(form, text="Allocation des canaux").grid(row=r, column=0, sticky="w")
        self.alloc = tk.StringVar(value=self.params["allocation"])
        ttk.Combobox(form, textvariable=self.alloc, values=be.ALLOCATION_STRATEGIES,
                     state="readonly", width=12).grid(row=r, column=1, padx=4)
        ttk.Label(form, text="Environnement (préréglage n)").grid(row=r + 1, column=0, sticky="w")
        self.env = tk.StringVar(value="")
        cb = ttk.Combobox(form, textvariable=self.env, values=list(be.ENVIRONMENTS),
                          state="readonly", width=12)
        cb.grid(row=r + 1, column=1, padx=4)
        cb.bind("<<ComboboxSelected>>", self._on_env)

        btns = ttk.Frame(left)
        btns.pack(fill=tk.X, pady=6)
        calc = ttk.Button(btns, text="▶ Calculer  (Entrée)", command=self.compute)
        calc.grid(row=0, column=0, columnspan=2, sticky="ew", pady=1)
        for k, (txt, cmd) in enumerate((("Comparer N = 3, 4, 7, 9, 12", self.compare_window),
                                        ("Comparer environnements", self.env_window),
                                        ("Solutions capacité : TDMA / sectorisation", self.tdma_window),
                                        ("Sauvegarder", self.save), ("Enregistrer sous…", self.save_as),
                                        ("Ouvrir…", self.open), ("Exporter PNG", self.export_png),
                                        ("Exporter canaux (JSON)", self.export_json))):
            span = 2 if k < 3 else 1
            row = 1 + k if k < 3 else 4 + (k - 3) // 2
            col = 0 if k < 3 else (k - 3) % 2
            ttk.Button(btns, text=txt, command=cmd).grid(row=row, column=col, columnspan=span,
                                                         sticky="ew", pady=1, padx=1)
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)
        self.bind("<Return>", lambda _e: self.compute())

        ttk.Label(left, text="Détail des calculs", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(4, 0))
        self.out = tk.Text(left, width=44, height=8, font=("Consolas", 9), relief="flat",
                           background="#f6f6f6")
        self.out.pack(fill=tk.BOTH, expand=True)

        right = ttk.Frame(self, padding=(0, 6, 6, 0))
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        # 1) tuiles des résultats clés (toujours visibles)
        kpi = tk.Frame(right, background="white")
        kpi.pack(side=tk.TOP, fill=tk.X)
        self.tiles = {}
        for k, (key, lab) in enumerate((("R", "Rayon R"), ("D", "Distance D"), ("SIR", "S/I"),
                                        ("CH", "Canaux / cellule"), ("ACT", "Actifs / cellule"),
                                        ("SITES", "Sites (zone)"))):
            f = tk.Frame(kpi, background="#eef1f7", padx=10, pady=4)
            f.grid(row=0, column=k, sticky="nsew", padx=3, pady=3)
            kpi.columnconfigure(k, weight=1)
            tk.Label(f, text=lab, background="#eef1f7", foreground="#52648d",
                     font=("Segoe UI", 9)).pack(anchor="w")
            v = tk.Label(f, text="—", background="#eef1f7", foreground="#2e3e64",
                         font=("Segoe UI", 15, "bold"))
            v.pack(anchor="w")
            self.tiles[key] = v
        # 2) ligne d'information de la cellule cliquée (en bas, toujours visible)
        self.status = tk.Label(right, text="Cliquez sur une cellule de la carte pour voir son groupe et ses canaux.",
                               anchor="w", justify="left", wraplength=1000, background="#2e3e64",
                               foreground="white", font=("Segoe UI", 10), padx=8, pady=5)
        self.status.pack(side=tk.BOTTOM, fill=tk.X)
        # 3) carte : petite taille demandée, elle s'agrandit pour remplir l'espace
        self.fig = Figure(figsize=(5, 4))
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        tb = NavigationToolbar2Tk(self.canvas, right, pack_toolbar=False)
        tb.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.canvas.mpl_connect("button_press_event", self._on_click)
        self.canvas.mpl_connect("resize_event", self._on_resize)

    def _on_resize(self, _evt=None):
        # Recaler la figure sur la taille réelle (en pixels) du widget : évite que l'échelle
        # d'affichage Windows (125 %, 150 %…) fasse déborder la carte hors de la zone visible.
        w = self.canvas.get_tk_widget()
        pw, ph = w.winfo_width(), w.winfo_height()
        if pw > 1 and ph > 1:
            self.fig.set_size_inches(pw / self.fig.dpi, ph / self.fig.dpi, forward=False)
        try:
            self.fig.tight_layout()
        except Exception:
            pass
        self.canvas.draw_idle()

    # ----------------------------------------------------------- actions
    def _on_env(self, _evt=None):
        self.vars["Pathloss_exp"].set(str(be.ENVIRONMENTS[self.env.get()]))
        self.compute()

    def _read_form(self) -> dict:
        p = dict(self.params)
        for key, label, typ in FIELDS:
            raw = self.vars[key].get().strip().replace(",", ".")
            if raw == "" and key == "PL_d0_dB":
                p[key] = None
                continue
            try:
                p[key] = typ(float(raw)) if typ is int else typ(raw)
            except ValueError:
                raise ValueError(f"Valeur invalide pour « {label} » : {raw!r}")
        p["allocation"] = self.alloc.get()
        be.validate_params(p)
        return p

    def compute(self):
        try:
            self.params = self._read_form()
            self.res = be.compute_plan(self.params)
        except Exception as e:  # message clair pour l'utilisateur
            messagebox.showerror("Paramètres", str(e))
            return
        self._show_results()
        self.ax.clear()
        vz.draw_plan(self.ax, self.params, self.res,
                     show_channels=len(self.res["cells"]) <= 100)
        self.ax.set_title(f"Motif N = {self.params['N']} — grille {self.params['grid_rows']}×"
                          f"{self.params['grid_cols']} — trait plein : référence, pointillés : 6 co-canal",
                          loc="left", fontsize=10)
        self._on_resize()

    def _tile(self, key, txt, good=None):
        color = "#2e3e64" if good is None else ("#007a14" if good else "#c62324")
        self.tiles[key].config(text=txt, foreground=color)

    def _table_window(self, title, columns, rows, note=None, widths=None):
        win = tk.Toplevel(self)
        win.title(title)
        tv = ttk.Treeview(win, columns=columns, show="headings", height=len(rows))
        for i, c in enumerate(columns):
            tv.heading(c, text=c)
            tv.column(c, width=(widths or {}).get(i, 125), anchor="center")
        tv.tag_configure("ok", foreground="#007a14")
        tv.tag_configure("ko", foreground="#c62324")
        for vals, ok in rows:
            tv.insert("", tk.END, values=vals, tags=("ok" if ok else "ko",))
        tv.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        if note:
            ttk.Label(win, text=note, justify="left").pack(anchor="w", padx=8, pady=(0, 8))

    def tdma_window(self):
        """Pistes de correction de la capacité : 1 canal = 1 utilisateur, TDMA, sectorisation 7/21.
        Pour chaque cas, R retenu = min(R couverture, R capacité) : tous les actifs sont servis."""
        try:
            p = self._read_form()
        except Exception as e:
            messagebox.showerror("Paramètres", str(e))
            return
        base = be.compute_plan(p, with_grid=False)
        cols = ("Scénario", "S/I (dB)", f"≥ {p['SIR_min_dB']} dB ?", "Utilisateurs/cellule",
                "R couverture (km)", "R capacité (km)", "R retenu (km)", "Cellules",
                f"Sites ({p['Zone_km2']:.0f} km²)")
        rows = [((s["scenario"], f"{s['SIR_dB']:.2f}", "✓ oui" if s["SIR_ok"] else "✗ non",
                  s["users_per_cell"], f"{s['R_couverture_km']:.2f}", f"{s['R_capacite_km']:.2f}",
                  f"{s['R_retenu_km']:.2f}", s["cellules"], s["sites"]), s["SIR_ok"])
                for s in be.solution_scenarios(p)]
        tdma_users = rows[1][0][3]
        note = (f"Actifs par cellule avec R = {base['R_km']:.2f} km : {base['Actifs_cellule']:.0f}.\n"
                f"TDMA : 8 time-slots par porteuse, moins 2 pour la signalisation "
                f"→ {tdma_users} utilisateurs servis par cellule.\n"
                "R retenu = min(R couverture, R capacité) : dans chaque scénario, tous les utilisateurs "
                "actifs ont un canal.\n"
                "Sectorisation 3 × 120° : 2 interféreurs au lieu de 6, motif 7/21, 3 secteurs par site.")
        self._table_window(f"Solutions de capacité (N = {p['N']}, {p['Dst_ab']} ab./km², "
                           f"T_act = {p['T_act']})", cols, rows, note, widths={0: 250})

    def compare_window(self):
        try:
            p = self._read_form()
        except Exception as e:
            messagebox.showerror("Paramètres", str(e))
            return
        cols = ("N", "R (km)", "D (km)", "S/I (dB)", f"≥ {p['SIR_min_dB']} dB ?",
                "S/I pire cas (dB)", "Canaux/cellule", "Abonnés/cellule", "Actifs/cellule")
        rows = [((r["N"], f"{r['R_km']:.2f}", f"{r['D_km']:.2f}", f"{r['SIR_dB']:.2f}",
                  "✓ oui" if r["SIR_ok"] else "✗ non", f"{r['SIR_pire_cas_dB']:.2f}",
                  f"{r['channels_per_cell']:.2f}", f"{r['Abonnes_cellule']:.0f}",
                  f"{r['Actifs_cellule']:.0f}"), r["SIR_ok"])
                for r in be.compare_patterns(p, Ns=(3, 4, 7, 9, 12))]
        self._table_window(f"Comparaison des motifs (n = {p['Pathloss_exp']})", cols, rows)

    def env_window(self):
        try:
            p = self._read_form()
        except Exception as e:
            messagebox.showerror("Paramètres", str(e))
            return
        cols = ("Environnement", "n", "R (km)", "S/I (dB)", "N min (S/I)", "Surface (km²)",
                "Abonnés/cellule", f"Sites ({p['Zone_km2']:.0f} km²)")
        rows = [((e["environnement"], e["n"], f"{e['R_km']:.2f}", f"{e['SIR_dB']:.2f}",
                  e["N_min_for_SIR"], f"{e['Surface_cellule_km2']:.1f}",
                  f"{e['Abonnes_cellule']:.0f}", e["sites_needed"]), e["SIR_ok"])
                for e in be.compare_environments(p)]
        self._table_window(f"Comparaison des environnements (N = {p['N']})", cols, rows)

    def _show_results(self):
        p, r = self.params, self.res
        ok = "OK ✓" if r["SIR_ok"] else "NON RESPECTÉ ✗"
        cap = "OK ✓" if r["capacity_ok"] else f"INSUFFISANTE ✗ (x{r['capacity_ratio']:.1f})"
        lines = [
            f"P_TX            = {r['P_TX_dBm']:.1f} dBm",
            f"MAPL            = {r['MAPL_dB']:.2f} dB",
            f"PL(d0)          = {r['PL_d0_dB']:.2f} dB",
            f"Rayon R         = {r['R_km']:.3f} km",
            f"Distance D      = {r['D_km']:.3f} km",
            f"D/R = √(3N)     = {r['D_over_R']:.3f}",
            f"S/I             = {r['SIR_dB']:.2f} dB  {ok}",
            f"N min (S/I)     = {r['N_min_for_SIR']}",
            f"Canaux/cellule  = {r['channels_per_cell']:.2f}",
            f"  répartition   = {r['channels_per_group']}",
            f"Surface cellule = {r['Surface_cellule_km2']:.2f} km²",
            f"Abonnés/cellule = {r['Abonnes_cellule']:.0f}",
            f"Actifs/cellule  = {r['Actifs_cellule']:.1f}",
            f"Capacité        = {cap}",
            f"R max capacité  = {r['R_max_capacity_km']:.3f} km",
            f"Sites ({p['Zone_km2']:.0f} km²) = {r['sites_needed']}",
            f"D co-canal mesurée = {r['min_cochannel_distance_km']:.3f} km",
        ]
        self.out.delete("1.0", tk.END)
        self.out.insert(tk.END, "\n".join(lines))
        self._tile("R", f"{r['R_km']:.2f} km")
        self._tile("D", f"{r['D_km']:.2f} km")
        self._tile("SIR", f"{r['SIR_dB']:.2f} dB {'✓' if r['SIR_ok'] else '✗'}", r["SIR_ok"])
        self._tile("CH", f"{p['Nf']}/{p['N']} = {r['channels_per_cell']:.1f}")
        self._tile("ACT", f"{r['Actifs_cellule']:.0f} {'✓' if r['capacity_ok'] else '✗'}", r["capacity_ok"])
        self._tile("SITES", f"{r['sites_needed']}")

    def _on_click(self, event):
        if self.res is None or event.inaxes is not self.ax:
            return
        R = self.res["R_km"]
        best = min(self.res["cells"], key=lambda c: math.hypot(c["x_km"] - event.xdata,
                                                               c["y_km"] - event.ydata))
        if math.hypot(best["x_km"] - event.xdata, best["y_km"] - event.ydata) > R:
            return
        self.status.config(text=f"Cellule {best['id']} (ligne {best['row']}, colonne {best['col']}) — "
                                f"groupe {best['group_name']} — {len(best['channels'])} canaux : "
                                f"{', '.join(map(str, best['channels']))}")

    def save(self):
        try:
            be.save_params(self._read_form(), self.params_path)
            messagebox.showinfo("Sauvegarde", f"Paramètres enregistrés dans {self.params_path}")
        except Exception as e:
            messagebox.showerror("Sauvegarde", str(e))

    def save_as(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            self.params_path = Path(path)
            self.save()

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            self.params = be.load_params(path)
        except Exception as e:
            messagebox.showerror("Ouverture", str(e))
            return
        self.params_path = Path(path)
        for key, _, _ in FIELDS:
            val = self.params.get(key)
            self.vars[key].set("" if val is None else str(val))
        self.alloc.set(self.params["allocation"])
        self.compute()

    def export_png(self):
        if self.res is None:
            return
        default = f"plan_N{self.params['N']}_{self.params['grid_rows']}x{self.params['grid_cols']}.png"
        path = filedialog.asksaveasfilename(defaultextension=".png", initialfile=default,
                                            filetypes=[("PNG", "*.png")])
        if path:
            vz.plot_plan(self.params, self.res, path)
            messagebox.showinfo("Export", f"Figure exportée : {path}")

    def export_json(self):
        if self.res is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".json",
                                            initialfile=f"cellules_N{self.params['N']}.json",
                                            filetypes=[("JSON", "*.json")])
        if path:
            data = [{k: c[k] for k in ("id", "row", "col", "group_name", "channels")}
                    for c in self.res["cells"]]
            Path(path).write_text(json.dumps(data, indent=1), encoding="utf-8")
            messagebox.showinfo("Export", f"Affectation exportée : {path}")


if __name__ == "__main__":
    App(HERE / "params.json").mainloop()
