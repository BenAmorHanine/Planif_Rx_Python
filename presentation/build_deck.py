"""
build_deck.py — Génère la présentation PowerPoint du mini-projet 2 à partir du modèle fourni
(TPs/Présentation Entreprise Professionnel Classique Bleu Blanc.pptx, réorganisé dans
_base_template.pptx) et des résultats calculés par back_end.py.

Tous les chiffres des diapositives viennent du code : si params.json change, relancer
    python main.py              (régénère les figures dans outputs/)
    python presentation/build_deck.py
Le discours est écrit dans les notes du présentateur et dans Discours_presentation.md.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches as In, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import back_end as be  # noqa: E402
import visualisation as vz  # noqa: E402

OUT = ROOT / "outputs"
NAVY = RGBColor(0x2E, 0x3E, 0x64)
MID = RGBColor(0x52, 0x64, 0x8D)
TINT = RGBColor(0xEE, 0xF1, 0xF7)
SOFT = RGBColor(0xB8, 0xC3, 0xDD)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x22, 0x22, 0x22)
OK = RGBColor(0x00, 0x7A, 0x14)
KO = RGBColor(0xC6, 0x23, 0x24)
GRID = RGBColor(0xE0, 0xE0, 0xE0)
TITLE_FONT, BODY_FONT = "Cambria", "Calibri"


# ---------------------------------------------------------------- formatage
def fr(x: float, d: int = 2) -> str:
    """Nombre au format français : virgule décimale, espace des milliers."""
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s


# ---------------------------------------------------------------- helpers
def fix_fonts(slide):
    """Remplace les polices Canva (sous-ensembles embarqués) par des polices sûres."""
    for el in slide._element.iter(qn("a:latin"), qn("a:ea"), qn("a:cs")):
        tf = el.get("typeface", "")
        if "Imbue" in tf:
            el.set("typeface", TITLE_FONT)
        elif "Agrandir" in tf:
            el.set("typeface", BODY_FONT)


def shp(slide, name):
    for s in slide.shapes:
        if s.name == name:
            return s
    raise KeyError(name)


def remove(*shapes):
    for s in shapes:
        s._element.getparent().remove(s._element)


def place(s, x, y, w, h):
    s.left, s.top, s.width, s.height = In(x), In(y), In(w), In(h)


def nb(t: str) -> str:
    """Espaces insécables avant ? : ; ! (typographie française, évite les orphelins)."""
    for c in "?:;!":
        t = t.replace(" " + c, "\u00a0" + c)
    return t


def _style_runs(tf, paras, size, bold, color, align, font, italic, space_after, line_spacing=None):
    for p, para in zip(tf.paragraphs, paras):
        if align is not None:
            p.alignment = align
        if line_spacing is not None:
            p.line_spacing = line_spacing
        if space_after is not None:
            p.space_after = Pt(space_after)
        runs = para if isinstance(para, list) else [(para, {})]
        for r, (_, o) in zip(p.runs, runs):
            f = r.font
            sz = o.get("size", size)
            if sz:
                f.size = Pt(sz)
            b = o.get("bold", bold)
            if b is not None:
                f.bold = b
            it = o.get("italic", italic)
            if it is not None:
                f.italic = it
            c = o.get("color", color)
            if c is not None:
                f.color.rgb = c
            fn = o.get("font", font)
            if fn:
                f.name = fn


def set_text(s, paras, size=None, bold=None, color=None, align=None, font=None,
             italic=None, space_after=None, line_spacing=None):
    """Remplace le texte d'une forme du modèle en conservant le style du 1er paragraphe."""
    body = s.text_frame._txBody
    ps = body.findall(qn("a:p"))
    pPr = ps[0].find(qn("a:pPr"))
    r0 = ps[0].find(qn("a:r"))
    rPr = r0.find(qn("a:rPr")) if r0 is not None else ps[0].find(qn("a:endParaRPr"))
    for p in ps:
        body.remove(p)
    for para in paras:
        runs = para if isinstance(para, list) else [(para, {})]
        p = etree.SubElement(body, qn("a:p"))
        if pPr is not None:
            p.append(copy.deepcopy(pPr))
        for text, _ in runs:
            r = etree.SubElement(p, qn("a:r"))
            if rPr is not None:
                rp = copy.deepcopy(rPr)
                rp.tag = qn("a:rPr")
                r.append(rp)
            else:
                etree.SubElement(r, qn("a:rPr"))
            etree.SubElement(r, qn("a:t")).text = nb(text)
    _style_runs(s.text_frame, paras, size, bold, color, align, font, italic, space_after, line_spacing)
    return s


def text(slide, x, y, w, h, paras, size=24, bold=False, color=NAVY, align=PP_ALIGN.LEFT,
         font=BODY_FONT, anchor=MSO_ANCHOR.TOP, italic=None, space_after=None, name=None):
    tb = slide.shapes.add_textbox(In(x), In(y), In(w), In(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, In(0.08))
    paras = paras if isinstance(paras, list) else [paras]
    for k, para in enumerate(paras):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        runs = para if isinstance(para, list) else [(para, {})]
        for t, _ in runs:
            p.add_run().text = nb(t)
    _style_runs(tf, paras, size, bold, color, align, font, italic, space_after)
    return tb


def box(slide, x, y, w, h, fill=TINT, line=None, radius=0.08, name=None):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, In(x), In(y), In(w), In(h))
    s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(2)
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def title(slide, name, txt, y=0.55, size=66, x=1.0, w=18.0, h=1.5, color=None):
    s = shp(slide, name)
    place(s, x, y, w, h)
    set_text(s, [txt], size=size, align=PP_ALIGN.CENTER, font=TITLE_FONT, color=color)
    return s


def table(slide, x, y, w, rows, col_w, row_h=0.62, size=22, header_size=None,
          bold_rows=(), cell_colors=None):
    nr, nc = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nr, nc, In(x), In(y), In(w), In(row_h * nr))
    tbl = gf.table
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = In(cw)
    for i in range(nr):
        tbl.rows[i].height = In(row_h)
        for j in range(nc):
            c = tbl.cell(i, j)
            c.text = str(rows[i][j])
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.margin_left = c.margin_right = In(0.12)
            c.fill.solid()
            c.fill.fore_color.rgb = NAVY if i == 0 else (WHITE if i % 2 else TINT)
            for p in c.text_frame.paragraphs:
                p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
                for r in p.runs:
                    r.font.name = BODY_FONT
                    r.font.size = Pt(header_size or size) if i == 0 else Pt(size)
                    r.font.bold = i == 0 or i in bold_rows
                    r.font.color.rgb = WHITE if i == 0 else INK
                    if cell_colors and (i, j) in cell_colors:
                        r.font.color.rgb = cell_colors[(i, j)]
                        r.font.bold = True
    return gf


def _manual_plot_layout(chart, x, y, w, h):
    plot = chart._chartSpace.chart.plotArea
    old = plot.find(qn("c:layout"))
    if old is not None:
        plot.remove(old)
    xml = ('<c:layout xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">'
           '<c:manualLayout><c:layoutTarget val="inner"/><c:xMode val="edge"/><c:yMode val="edge"/>'
           f'<c:x val="{x}"/><c:y val="{y}"/><c:w val="{w}"/><c:h val="{h}"/></c:manualLayout></c:layout>')
    plot.insert(0, etree.fromstring(xml))


def column_chart(slide, x, y, w, h, cats, vals, fmt='0.0', colors=None, vmax=None,
                 chart_title=None, layout=(0.09, 0.12, 0.88, 0.74), label_size=20):
    cd = CategoryChartData()
    cd.categories = cats
    cd.add_series("s", vals)
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, In(x), In(y), In(w), In(h), cd)
    ch = gf.chart
    ch.font.name = BODY_FONT
    ch.font.size = Pt(20)
    ch.font.color.rgb = MID
    ch.has_legend = False
    if chart_title:
        ch.has_title = True
        ch.chart_title.text_frame.text = chart_title
        f = ch.chart_title.text_frame.paragraphs[0].runs[0].font
        f.size, f.bold, f.color.rgb, f.name = Pt(22), True, NAVY, BODY_FONT
    else:
        ch.has_title = False
    plot = ch.plots[0]
    plot.gap_width = 70
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = fmt, False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold, dl.font.color.rgb = Pt(label_size), True, INK
    ser = plot.series[0]
    for k in range(len(vals)):
        pt = ser.points[k]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = colors[k] if colors else NAVY
    va = ch.value_axis
    va.minimum_scale = 0
    if vmax:
        va.maximum_scale = vmax
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = GRID
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(18)
    va.tick_labels.font.color.rgb = MID
    ca = ch.category_axis
    ca.format.line.color.rgb = GRID
    ca.tick_labels.font.size = Pt(20)
    ca.tick_labels.font.color.rgb = INK
    _manual_plot_layout(ch, *layout)
    return gf


def card(slide, x, y, w, h, heading, lines, size=22, head_size=24, fill=TINT):
    box(slide, x, y, w, h, fill=fill)
    paras = [[(heading, {"bold": True, "size": head_size})]] + [[(l, {})] for l in lines]
    return text(slide, x + 0.25, y + 0.2, w - 0.5, h - 0.4, paras, size=size, color=INK,
                space_after=8)


# ---------------------------------------------------------------- données
params = be.load_params(ROOT / "params.json")
params["N"] = 9
res = be.compute_plan(params)
cmp_all = {r["N"]: r for r in be.compare_patterns(params, Ns=(3, 4, 7, 9, 12))}
envs = be.compare_environments(params)
dens = be.density_sweep(params)
sols = be.solution_scenarios(params)
min_ch, max_ch = min(res["channels_per_group"]), max(res["channels_per_group"])

# figures spécifiques aux diapositives
map_png = OUT / "slide_map_N9.png"
with vz.plt.rc_context({"font.size": 14}):
    fig, ax = vz.plt.subplots(figsize=(8.2, 7.2))
    vz.draw_plan(ax, params, res)
    fig.tight_layout()
    fig.savefig(map_png, dpi=200, facecolor="white")
    vz.plt.close(fig)
alloc_rr, alloc_ct = OUT / "slide_alloc_rr.png", OUT / "slide_alloc_ct.png"
with vz.plt.rc_context({"font.size": 15}):
    vz.plot_allocation(be.allocate_channels(124, 9, "round_robin"), "round_robin", str(alloc_rr),
                       figsize=(8, 4.2), show_title=False)
    vz.plot_allocation(be.allocate_channels(124, 9, "contiguous"), "contiguous", str(alloc_ct),
                       figsize=(8, 4.2), show_title=False)

prs = Presentation(HERE / "_base_template.pptx")
S = list(prs.slides)
for s in S:
    fix_fonts(s)

# ---------------------------------------------------------------- 1. Titre
s = S[0]
t = shp(s, "TextBox 3")
place(t, 2.0, 2.9, 16.0, 3.6)
set_text(t, ["Planification d'un réseau GSM avec Python"], size=92, align=PP_ALIGN.CENTER)
text(s, 2.5, 6.9, 15.0, 1.2,
     "Outil de dimensionnement radio : couverture, réutilisation, S/I et capacité",
     size=32, align=PP_ALIGN.CENTER)
for name, txt, x, w, al in (("TextBox 5", "RT5 · Planification et optimisation des réseaux", 0.83, 10, PP_ALIGN.LEFT),
                            ("TextBox 7", "Décembre 2026", 11.17, 8, PP_ALIGN.RIGHT),
                            ("TextBox 4", "Mini-projet 2 · Encadrant : Dr. M. Afif", 0.83, 10, PP_ALIGN.LEFT)):
    b = shp(s, name)
    b.left, b.width = In(x), In(w)
    set_text(b, [txt], size=22, align=al)
TEAM = ["Hanine BEN AMOR", "Farah AYEB", "Emna DRIHEM", "Yassmine FERJANI"]
b = shp(s, "TextBox 6")
place(b, 7.17, 9.85, 12.0, 1.0)
set_text(b, [f"Présenté par : {TEAM[0]} · {TEAM[1]}", f"{TEAM[2]} · {TEAM[3]}"], size=22,
         align=PP_ALIGN.RIGHT, line_spacing=1.0)

# ---------------------------------------------------------------- 2. Contexte
s = S[1]
title(s, "TextBox 6", "Contexte et problématique", y=1.6, x=2.0, w=16.0)
t = shp(s, "TextBox 5")
place(t, 3.0, 3.6, 14.0, 2.4)
set_text(t, [f"Quel motif cellulaire et quel rayon de cellule garantissent S/I ≥ "
             f"{params['SIR_min_dB']} dB tout en servant {params['Dst_ab']} abonnés/km², "
             f"avec seulement {params['Nf']} canaux GSM 900 ?"], size=34, align=PP_ALIGN.CENTER)
t = shp(s, "TextBox 4")
place(t, 3.0, 6.5, 14.0, 3.0)
set_text(t, ["Livrable : un outil Python paramétrable (params.json), testé et visualisable",
             "Il relie bilan de liaison, réutilisation, interférence co-canal et trafic",
             "Sortie : un plan cellulaire 7×7 et des recommandations chiffrées"],
         size=26, align=PP_ALIGN.CENTER, space_after=10)

# ---------------------------------------------------------------- 3. Démarche
s = S[2]
title(s, "TextBox 22", "Démarche : un mini-cycle logiciel", y=1.3)
steps = [("TextBox 18", "TextBox 14", 1.12, "Spécification", "params.json : puissances, canaux, motif, trafic, propagation"),
         ("TextBox 20", "TextBox 16", 5.63, "Back-end", "Bilan de liaison, D, S/I, capacité, allocation"),
         ("TextBox 19", "TextBox 15", 10.13, "Front-end", "Interface Tkinter, carte 7×7, exports PNG / CSV"),
         ("TextBox 21", "TextBox 17", 14.68, "Validation", "21 tests unitaires et analyse critique")]
for hn, dn, gx, head, desc in steps:
    h = shp(s, hn)
    place(h, gx + 0.1, 5.2, 3.57, 1.0)
    set_text(h, [head], size=34, align=PP_ALIGN.CENTER, line_spacing=1.0)
    d = shp(s, dn)
    place(d, gx + 0.3, 6.6, 3.17, 3.2)
    set_text(d, [desc], size=26, align=PP_ALIGN.CENTER, line_spacing=1.05)

# ---------------------------------------------------------------- 4. Paramètres
s = S[3]
t = shp(s, "TextBox 6")
place(t, 0.9, 3.3, 7.3, 4.2)
set_text(t, ["Paramètres d'entrée"], size=76, align=PP_ALIGN.CENTER)
remove(shp(s, "TextBox 5"))
rows = [("Paramètre", "Clé JSON", "Valeur"),
        ("Puissance BTS", "P_BTS_dBm", f"{params['P_BTS_dBm']} dBm"),
        ("Puissance mobile", "P_MS_dBm", f"{params['P_MS_dBm']} dBm"),
        ("Sensibilité récepteur", "P_sens_dBm", f"{params['P_sens_dBm']} dBm".replace("-", "−")),
        ("Gain d'antenne forfaitaire", "G_ant", f"{params['G_ant']} dB"),
        ("Canaux disponibles", "Nf", f"{params['Nf']}"),
        ("Fréquence porteuse", "f_port_MHz", f"{params['f_port_MHz']} MHz"),
        ("Motif cellulaire", "N", "3 / 7 / 9"),
        ("S/I minimal", "SIR_min_dB", f"{params['SIR_min_dB']} dB"),
        ("Densité d'abonnés", "Dst_ab", f"{params['Dst_ab']} ab./km²"),
        ("Taux d'activité", "T_act", f"{params['T_act'] * 100:.0f} %"),
        ("Exposant de propagation", "Pathloss_exp", fr(params["Pathloss_exp"], 1)),
        ("Distance de référence", "d0_km", f"{params['d0_km']} km")]
table(s, 10.0, 0.75, 9.2, rows, (4.2, 2.6, 2.4), row_h=0.58, size=20)
t = shp(s, "TextBox 4")
place(t, 10.0, 8.6, 9.2, 2.2)
set_text(t, [[("Hypothèses : ", {"bold": True}),
              ("modèle log-distance, PL(d0) en espace libre (Friis), gain d'antenne forfaitaire, "
               "hexagones parfaits sans relief, seul le 1er anneau de 6 interféreurs.", {})]],
         size=20, align=PP_ALIGN.LEFT, color=INK)

# ---------------------------------------------------------------- 5. Bilan de liaison
s = S[4]
title(s, "TextBox 5", "Bilan de liaison → rayon de cellule", y=0.7)
t = shp(s, "TextBox 3")
place(t, 2.5, 2.5, 15.0, 2.7)
E = (res["MAPL_dB"] - res["PL_d0_dB"])
set_text(t, [f"MAPL = P_TX − P_sens + G_ant = {params['P_MS_dBm']} − ({params['P_sens_dBm']}) + {params['G_ant']} = {fr(res['MAPL_dB'], 0)} dB".replace("-", "−"),
             f"PL(d0) = 32,44 + 20·log(900) + 20·log(1) = {fr(res['PL_d0_dB'])} dB",
             f"R = d0 · 10^((MAPL − PL(d0)) / 10n) = 10^({fr(E)} / {fr(10 * params['Pathloss_exp'], 0)}) = {fr(res['R_km'])} km"],
         size=28, align=PP_ALIGN.CENTER, space_after=10)
t = shp(s, "TextBox 4")
place(t, 2.5, 5.4, 15.0, 1.1)
set_text(t, ["P_TX = min(43 ; 23) dBm : la liaison montante (mobile) est la plus défavorable, "
             "c'est elle qui fixe la couverture."], size=24, align=PP_ALIGN.CENTER)
for k, (val, lab) in enumerate(((f"{fr(res['MAPL_dB'], 0)} dB", "MAPL"),
                                (f"{fr(res['PL_d0_dB'], 1)} dB", "PL(d0) à 1 km"),
                                (f"{fr(res['R_km'])} km", "Rayon de cellule R"))):
    x = 3.2 + k * 4.2
    box(s, x, 6.9, 3.6, 2.6, fill=WHITE)
    text(s, x, 7.1, 3.6, 1.3, val, size=50, bold=True, font=TITLE_FONT, align=PP_ALIGN.CENTER)
    text(s, x, 8.45, 3.6, 0.8, lab, size=22, color=INK, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------- 6. Réutilisation & S/I
s = S[5]
t = shp(s, "TextBox 6")
place(t, 0.9, 3.3, 7.3, 4.2)
set_text(t, ["Réutilisation et S/I"], size=76, align=PP_ALIGN.CENTER)
remove(shp(s, "TextBox 5"), shp(s, "TextBox 4"))
box(s, 10.2, 1.1, 8.9, 2.9, fill=NAVY)
text(s, 10.2, 1.3, 8.9, 2.5, ["D = R · √(3N)", "S/I = (1/6) · (D/R)ⁿ"], size=40, bold=True,
     color=WHITE, font=TITLE_FONT, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, space_after=6)
text(s, 10.2, 4.4, 8.9, 6.2,
     [[("Motif : ", {"bold": True}), ("N = i² + ij + j² → 3, 4, 7, 9, 12…", {})],
      [("Géométrie : ", {"bold": True}), (f"D/R = √(3N) ; pour N = 9, D = {fr(be.reuse_ratio(9))} R", {})],
      [("Interférence : ", {"bold": True}), ("seules les 6 cellules co-canal du 1er anneau sont prises en compte", {})],
      [("En dB : ", {"bold": True}), ("S/I = 10·n·log(D/R) − 10·log 6", {})],
      [("Compromis : ", {"bold": True}), ("N ↑ ⇒ S/I ↑ mais Nf/N canaux par cellule ↓", {})]],
     size=26, color=INK, space_after=22)

# ---------------------------------------------------------------- 7. Architecture
s = S[6]
t = shp(s, "TextBox 25")
place(t, 1.9, 3.6, 6.9, 4.0)
set_text(t, ["Architecture", "de l'outil"], size=68, align=PP_ALIGN.CENTER)
remove(*[shp(s, f"Group {k}") for k in (7, 10, 13, 16, 19, 22)])
modules = [("params.json", "paramètres modifiables et sauvegardés"),
           ("back_end.py", "calculs radio et allocation"),
           ("visualisation.py", "carte hexagonale et graphiques"),
           ("front_end.py", "interface Tkinter interactive"),
           ("main.py", "exports PNG, CSV, JSON, Markdown"),
           ("tests/", "21 tests unitaires")]
for k, (mod, desc) in enumerate(modules):
    y = 1.75 + k * 1.3
    filled = k % 2 == 1
    p = box(s, 9.5, y, 8.6, 1.0, fill=NAVY if filled else WHITE, line=None if filled else NAVY, radius=0.5)
    tf = p.text_frame
    tf.margin_left = tf.margin_right = In(0.2)
    para = tf.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    for txt, b in ((mod, True), (" — " + desc, False)):
        r = para.add_run()
        r.text = txt
        r.font.size, r.font.bold, r.font.name = Pt(24), b, BODY_FONT
        r.font.color.rgb = WHITE if filled else NAVY

# ---------------------------------------------------------------- 8..14 : diapositives « T8 »
for s in (S[7], S[8], S[9], S[10], S[12], S[13]):
    remove(*[shp(s, f"Group {k}") for k in (3, 5, 7, 9, 11)])

# 8. Tableau comparatif
s = S[7]
title(s, "TextBox 2", "Résultats comparatifs : N = 3, 7, 9")
rows = [("Motif N", "R (km)", "D (km)", "S/I (dB)", "S/I ≥ 17 dB", "Canaux / cellule", "Abonnés / cellule", "Actifs / cellule")]
colors = {}
for i, N in enumerate((3, 7, 9), start=1):
    r = cmp_all[N]
    rows.append((str(N), fr(r["R_km"]), fr(r["D_km"]), fr(r["SIR_dB"]),
                 "✓ oui" if r["SIR_ok"] else "✗ non", fr(r["channels_per_cell"]),
                 fr(r["Abonnes_cellule"], 0), fr(r["Actifs_cellule"], 0)))
    colors[(i, 4)] = OK if r["SIR_ok"] else KO
table(s, 1.0, 2.5, 18.0, rows, (1.7, 1.9, 1.9, 2.0, 2.4, 2.6, 2.8, 2.7), row_h=0.9, size=26,
      header_size=22, bold_rows=(3,), cell_colors=colors)
takeaways = [("R ne dépend pas de N", f"R = {fr(res['R_km'])} km pour les trois motifs : il ne dépend que du bilan de liaison."),
             ("N : interférence contre capacité", f"N ↑ ⇒ D et S/I ↑, mais les canaux par cellule chutent ({fr(cmp_all[3]['channels_per_cell'], 1)} → {fr(cmp_all[9]['channels_per_cell'], 1)})."),
             ("Seul N = 9 est conforme", f"S/I = {fr(cmp_all[9]['SIR_dB'])} dB, soit une marge de {fr(cmp_all[9]['SIR_dB'] - params['SIR_min_dB'])} dB seulement.")]
for k, (h, l) in enumerate(takeaways):
    card(s, 1.0 + k * 6.1, 6.6, 5.8, 3.4, h, [l], size=24, head_size=26)

# 9. Plan cellulaire
s = S[8]
title(s, "TextBox 2", "Plan cellulaire 7×7 — motif N = 9")
s.shapes.add_picture(str(map_png), In(0.7), In(2.15), height=In(8.7))
leg = [[(f"{be.group_name(g)}", {"bold": True}), (f"  {len(ch)} canaux : " + ", ".join(map(str, ch[:5])) + ", …", {})]
       for g, ch in enumerate(res["groups"])]
box(s, 11.3, 2.3, 8.0, 8.4, fill=TINT)
text(s, 11.6, 2.45, 7.5, 0.6, "Groupes de fréquences (allocation entrelacée)", size=22, bold=True)
text(s, 11.6, 3.1, 7.5, 4.6, leg, size=20, color=INK, space_after=2)
text(s, 11.6, 7.75, 7.5, 2.9,
     [[("Trait plein : ", {"bold": True}), ("cellule de référence (A)", {})],
      [("Pointillés : ", {"bold": True}), ("ses 6 cellules co-canal", {})],
      [("Cercle : ", {"bold": True}), (f"rayon D = {fr(res['D_km'])} km = distance mesurée", {})],
      [("R = ", {"bold": True}), (f"{fr(res['R_km'])} km, S/I = {fr(res['SIR_dB'])} dB", {})]],
     size=20, color=INK, space_after=4)

# 10. Allocation
s = S[9]
title(s, "TextBox 2", f"Allocation des {params['Nf']} canaux sur 9 groupes")
text(s, 0.8, 2.05, 8.9, 0.6, "Allocation contiguë", size=24, bold=True, align=PP_ALIGN.CENTER)
text(s, 10.3, 2.05, 8.9, 0.6, "Allocation entrelacée (round-robin)", size=24, bold=True, align=PP_ALIGN.CENTER)
s.shapes.add_picture(str(alloc_ct), In(1.15), In(2.65), width=In(8.2))
s.shapes.add_picture(str(alloc_rr), In(10.65), In(2.65), width=In(8.2))
rest = params["Nf"] % 9
card(s, 0.8, 7.2, 8.9, 3.2, "Contiguë : blocs de numéros croissants",
     [f"Groupe A = canaux 1 à {max_ch}, B = {max_ch + 1} à {2 * max_ch}… Simple, mais les canaux d'une "
      "même cellule sont adjacents (écart 1) : interférence de canal adjacent."], size=22)
card(s, 10.3, 7.2, 8.9, 3.2, "Entrelacée (retenue) : canal k → groupe (k−1) mod 9",
     [f"Écart de 9 canaux dans chaque groupe. Reste {params['Nf']} mod 9 = {rest} : groupes A–G à "
      f"{max_ch} canaux, H–I à {min_ch}. Chaque cellule reçoit son groupe et sa liste exacte de canaux."],
     size=22, fill=SOFT)

# 11. Validation S/I
s = S[10]
title(s, "TextBox 2", f"Validation du critère S/I ≥ {params['SIR_min_dB']} dB")
Ns = (3, 4, 7, 9, 12)
vmax = 25
lay = (0.09, 0.06, 0.88, 0.80)
cx, cy, cw, chh = 0.8, 2.3, 11.2, 8.3
column_chart(s, cx, cy, cw, chh, [f"N = {N}" for N in Ns], [cmp_all[N]["SIR_dB"] for N in Ns],
             fmt='0.0" dB"', colors=[OK if cmp_all[N]["SIR_ok"] else KO for N in Ns], vmax=vmax,
             layout=lay)
y17 = cy + chh * (lay[1] + lay[3] * (1 - params["SIR_min_dB"] / vmax))
x0, x1 = cx + cw * lay[0], cx + cw * (lay[0] + lay[2])
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, In(x0), In(y17), In(x1), In(y17))
ln.line.color.rgb, ln.line.width, ln.line.dash_style = INK, Pt(2.5), MSO_LINE_DASH_STYLE.DASH
text(s, x0 + 0.1, y17 - 0.62, 4.5, 0.55, f"Seuil {params['SIR_min_dB']} dB", size=20, bold=True, color=INK)
worst9 = be.sir_db_worst_case(9, params["Pathloss_exp"])
card(s, 12.5, 2.5, 6.8, 7.9, "Verdict et solutions",
     ["N = 3, 4 et 7 sont rejetés ; N = 9 est retenu (marge 0,27 dB).",
      f"Pire cas du cours, (q−1)ⁿ/6 : {fr(worst9, 1)} dB pour N = 9, d'où la nécessité d'une marge.",
      "Augmenter N (9, 12) : S/I ↑ mais capacité ↓.",
      "Sectoriser à 120° : 2 interféreurs au lieu de 6, soit +4,8 dB.",
      "Réduire R ne change pas S/I (D/R constant) : cela augmente la capacité par km².",
      "Saut de fréquence, DTX et contrôle de puissance."], size=22)

# 12. Capacité : chiffres clés
s = S[11]
title(s, "TextBox 19", "La capacité est le vrai verrou", y=0.7)
text(s, 1.0, 2.35, 18.0, 1.0,
     f"R = {fr(res['R_km'])} km ⇒ {fr(res['Surface_cellule_km2'], 1)} km² par cellule × {params['Dst_ab']} ab./km² "
     f"× {params['T_act'] * 100:.0f} % d'activité", size=26, color=INK, align=PP_ALIGN.CENTER)
stats = [("TextBox 15", 1.2, 3.8, fr(res["Abonnes_cellule"], 0), "abonnés par cellule"),
         ("TextBox 16", 5.74, 7.85, f"{min_ch}–{max_ch}", "canaux par cellule"),
         ("TextBox 18", 10.27, 3.8, fr(res["Actifs_cellule"], 0), "utilisateurs actifs simultanés"),
         ("TextBox 17", 14.8, 7.85, f"×{fr(res['capacity_ratio'], 1)}", "de dépassement de capacité")]
for name, x, y, val, lab in stats:
    b = shp(s, name)
    place(b, x, y, 4.0, 2.6)
    set_text(b, [[(val, {"size": 72, "bold": True})], [(lab, {"size": 24, "bold": False})]],
             align=PP_ALIGN.CENTER, line_spacing=1.0)
    for para in b.text_frame.paragraphs:
        para.space_before = Pt(0)
        para.space_after = Pt(0)

# 13. Densité
s = S[12]
title(s, "TextBox 2", "Impact de la densité d'abonnés")
column_chart(s, 0.8, 2.3, 11.2, 8.3, [str(d["Dst_ab"]) for d in dens], [d["R_max_capacity_km"] for d in dens],
             fmt='0.00" km"', colors=[NAVY if d["Dst_ab"] == params["Dst_ab"] else SOFT for d in dens],
             chart_title=f"Rayon maximal imposé par la capacité ({min_ch} canaux) selon la densité (ab./km²)",
             layout=(0.09, 0.14, 0.88, 0.72), label_size=18)
d1 = next(d for d in dens if d["Dst_ab"] == 1)
card(s, 12.5, 2.5, 6.8, 7.9, "Lecture",
     ["Canaux nécessaires = surface × Dst_ab × T_act : proportionnels à la densité.",
      f"À R = {fr(res['R_km'])} km, même 1 ab./km² donne {fr(d1['Actifs_cellule'], 0)} actifs > {min_ch} canaux.",
      "R max ∝ 1/√Dst_ab : densité ×4 ⇒ rayon ÷2 ⇒ 4 fois plus de sites.",
      "Zone dense = planification orientée trafic, avec de petites cellules."], size=24)

# 14. Environnement
s = S[13]
title(s, "TextBox 2", "Impact de l'environnement")
cats = [f"{e['environnement']} (n = {fr(e['n'], 1)})" for e in envs]
column_chart(s, 0.8, 2.2, 9.0, 6.0, cats, [e["R_km"] for e in envs], fmt='0.00" km"',
             chart_title="Rayon de cellule R", layout=(0.1, 0.16, 0.86, 0.68), label_size=20)
column_chart(s, 10.2, 2.2, 9.0, 6.0, cats, [e["sites_needed"] for e in envs], fmt='0',
             chart_title=f"Sites pour couvrir {fr(params['Zone_km2'], 0)} km² (couverture seule)",
             layout=(0.1, 0.16, 0.86, 0.68), label_size=20)
for k, e in enumerate(envs):
    ok = "✓" if e["SIR_ok"] else "✗"
    card(s, 0.8 + k * 6.2, 8.5, 5.9, 2.0, f"{e['environnement'].capitalize()} : S/I = {fr(e['SIR_dB'], 1)} dB {ok}",
         [f"N minimal pour 17 dB : {e['N_min_for_SIR']}"], size=22, head_size=24)

# ---------------------------------------------------------------- 15. Solutions
s = S[14]
title(s, "TextBox 31", "Pistes de correction", y=0.9)
remove(*[shp(s, f"Freeform {k}") for k in range(13, 28)])
remove(shp(s, "TextBox 28"), shp(s, "TextBox 29"), shp(s, "TextBox 30"))
text(s, 1.0, 2.55, 18.0, 0.9,
     f"Zone de {fr(params['Zone_km2'], 0)} km², {params['Dst_ab']} ab./km², rayon retenu = min(couverture, capacité)",
     size=24, italic=True, color=INK, align=PP_ALIGN.CENTER)
labels = ["1 canal = 1 utilisateur", "TDMA (8 TS / porteuse)", "Sectorisation 7/21 + TDMA"]
for k, (g, sol) in enumerate(zip((1.90, 7.71, 13.51), sols)):
    lines = [f"{sol['users_per_cell']} utilisateurs / cellule",
             f"S/I = {fr(sol['SIR_dB'], 1)} dB",
             f"R = {fr(sol['R_retenu_km'])} km"]
    paras = [[(labels[k], {"bold": True, "size": 24})]] + [[(l, {})] for l in lines] + \
            [[(f"{sol['sites']} sites", {"bold": True, "size": 34, "font": TITLE_FONT})]]
    text(s, g + 0.15, 5.12, 4.29, 3.5, paras, size=22, color=INK, align=PP_ALIGN.CENTER,
         anchor=MSO_ANCHOR.MIDDLE, space_after=4)
text(s, 13.51, 4.35, 4.59, 0.6, "Recommandé", size=22, bold=True, align=PP_ALIGN.CENTER)
text(s, 1.9, 9.15, 16.2, 1.2,
     "La sectorisation améliore à la fois le S/I et la capacité : c'est la solution standard en GSM urbain.",
     size=24, color=INK, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------- 16. Conclusion
s = S[15]
t = shp(s, "TextBox 3")
place(t, 2.5, 1.6, 15.0, 1.9)
set_text(t, ["Conclusion"], size=100, align=PP_ALIGN.CENTER)
t = shp(s, "TextBox 4")
place(t, 2.5, 4.0, 15.0, 5.5)
sec = sols[2]
set_text(t, [[(f"N = 9 est le seul motif conforme : S/I = {fr(cmp_all[9]['SIR_dB'], 1)} dB pour un seuil de {params['SIR_min_dB']} dB", {"bold": False})],
             [(f"La couverture autorise R = {fr(res['R_km'], 1)} km, mais la capacité impose des cellules de quelques km", {"bold": False})],
             [(f"Recommandation : sectorisation 7/21 + TDMA → R ≈ {fr(sec['R_retenu_km'], 1)} km, environ {sec['sites']} sites pour {fr(params['Zone_km2'], 0)} km²", {"bold": True})],
             [("Merci de votre attention — questions ?", {"bold": True, "size": 36})]],
         size=28, align=PP_ALIGN.CENTER, space_after=16)

# ---------------------------------------------------------------- discours
SPEECH = [
    # 1
    "Bonjour. Nous sommes Hanine Ben Amor, Farah Ayeb, Emna Drihem et Yassmine Ferjani, et nous vous présentons le mini-projet 2 : "
    "un outil Python de planification radio pour un réseau GSM. Nous nous plaçons dans le rôle d'ingénieurs planification qui rendent "
    "compte de leur étude à leur direction : nous allons vous montrer les modèles utilisés, les résultats chiffrés, les décisions qu'ils impliquent, "
    "et une démonstration de l'outil en direct. Farah va commencer par le contexte.",
    # 2
    "La question posée est simple à formuler : avec seulement 124 canaux en GSM 900, quel motif cellulaire et quel rayon "
    "de cellule garantissent un rapport signal sur interférence d'au moins 17 dB, tout en servant 20 abonnés par kilomètre carré ? "
    "Pour y répondre, nous avons construit un outil paramétrable, testé et visualisable, qui relie les quatre notions du cours : "
    "bilan de liaison, réutilisation des fréquences, interférence co-canal et trafic.",
    # 3
    "Nous avons suivi un mini-cycle de développement en quatre étapes. D'abord la spécification : tous les paramètres sont dans un "
    "fichier params.json modifiable. Ensuite le back-end, qui contient tous les calculs radio. Puis le front-end : une interface "
    "graphique et une carte hexagonale. Enfin la validation : vingt et un tests unitaires et l'analyse critique que nous allons vous présenter.",
    # 4
    "Voici les paramètres d'entrée : une BTS à 43 dBm, un mobile à 23 dBm, une sensibilité de moins 100 dBm, 124 canaux à 900 MHz, "
    "un seuil de 17 dB, 20 abonnés par kilomètre carré dont 10 % actifs simultanément, et un exposant de propagation de 3,5, "
    "typique d'un milieu sub-urbain. Les hypothèses simplificatrices sont celles de l'énoncé : modèle log-distance, hexagones parfaits, "
    "et seul le premier anneau de six cellules interférentes.",
    # 5
    "Premier modèle : le bilan de liaison. On retient la puissance la plus faible, celle du mobile, car c'est la liaison montante qui "
    "limite la portée. Le MAPL vaut donc 23 plus 100 plus 2, soit 125 dB. L'affaiblissement de référence à 1 km est calculé en espace "
    "libre : 91,5 dB. En résolvant PL de R égal MAPL avec le modèle log-distance, on obtient un rayon de cellule de 9,05 km.",
    # 6
    "Deuxième modèle : la réutilisation. Pour un motif N, la distance entre deux cellules qui utilisent les mêmes canaux vaut R racine de 3N. "
    "Le S/I, avec six interféreurs, vaut un sixième de D sur R puissance n. Tout le dimensionnement repose sur un compromis : "
    "augmenter N éloigne les cellules co-canal et améliore le S/I, mais divise les 124 canaux en plus de groupes, donc moins de canaux par cellule.",
    # 7
    "Avant de conclure, voici comment notre outil est construit, avant de vous le montrer en direct. "
    "Il est organisé en modules séparés : params.json pour les paramètres, back_end pour les calculs, visualisation pour les figures, "
    "front_end pour l'interface Tkinter, où l'on modifie et sauvegarde les paramètres et où l'on clique sur une cellule pour voir ses canaux, "
    "main pour les exports, et un jeu de vingt et un tests unitaires qui vérifie notamment que la distance co-canal mesurée sur la carte vaut exactement D. "
    "Je passe maintenant à la démonstration.",
    # 8
    "Voici le tableau comparatif demandé. Premier constat : R est le même pour les trois motifs, car il ne dépend que du bilan de liaison. "
    "Deuxième constat : quand N passe de 3 à 9, le S/I passe de 8,9 à 17,3 dB, mais les canaux par cellule chutent de 41 à environ 14. "
    "Troisième constat : seul N égal 9 respecte le seuil, avec une marge très faible de 0,27 dB. Je laisse la parole à Yassmine pour le plan obtenu et la suite de l'analyse.",
    # 9
    "Voici le plan cellulaire généré, une grille de 7 par 7 avec le motif 9. Chaque couleur et chaque lettre correspond à un groupe de fréquences. "
    "La cellule centrale, encadrée, est notre référence ; les six cellules en pointillés utilisent les mêmes canaux, et elles sont toutes "
    "exactement sur le cercle de rayon D égal 47 km. C'est la vérification visuelle du modèle de réutilisation.",
    # 10
    "Pour l'allocation des 124 canaux, nous avons comparé deux stratégies. L'allocation contiguë donne des blocs de canaux consécutifs : simple, "
    "mais elle met des canaux adjacents dans la même cellule. Nous avons retenu l'allocation entrelacée : les canaux d'un même groupe sont espacés de 9. "
    "Comme 124 n'est pas un multiple de 9, les 7 canaux restants vont aux premiers groupes : sept groupes de 14 canaux et deux de 13.",
    # 11
    "Validation du critère S/I. Les motifs 3, 4 et 7 sont rejetés ; 9 et 12 passent. Si le critère n'était pas respecté, plusieurs solutions existent : "
    "augmenter N, au prix de la capacité ; sectoriser, ce qui réduit le nombre d'interféreurs de 6 à 2 et apporte près de 5 dB ; "
    "ou utiliser le saut de fréquence et le contrôle de puissance. Attention aussi : avec la formule du pire cas vue en cours, où l'interféreur est à D moins R, "
    "le motif 9 ne donne plus que 14 dB ; la marge de 0,27 dB est donc théorique. "
    "Point important : réduire R ne change pas le S/I, puisque seul le rapport D sur R intervient. "
    "En revanche, réduire R augmente la capacité, et c'est justement notre deuxième problème.",
    # 12
    "Car le vrai verrou, c'est la capacité. Avec 9 km de rayon, une cellule couvre 212 km², donc plus de 4 200 abonnés et 425 utilisateurs actifs "
    "simultanément, pour seulement 13 à 14 canaux. Le réseau est sous-dimensionné d'un facteur 32. "
    "Autrement dit : la couverture n'est pas le facteur limitant, c'est le trafic.",
    # 13
    "Ce graphique montre l'impact de la densité. Le nombre de canaux nécessaires est proportionnel à la densité, donc le rayon maximal admissible varie "
    "en un sur racine de la densité. À 20 abonnés par km², il faudrait des cellules de 1,6 km ; à 200 abonnés, 500 mètres. "
    "C'est exactement la logique du cours : en zone dense, on planifie d'abord la capacité, puis on vérifie la couverture.",
    # 14
    "L'environnement joue aussi. En rural, avec n égal 3, la cellule atteint 13 km et il suffit de 3 sites pour 1 000 km² ; en urbain, avec n égal 4, "
    "le rayon tombe à 6,9 km et il faut 9 sites. Mais l'effet est inverse sur l'interférence : en urbain, le signal s'atténue plus vite, le S/I monte à 20,9 dB "
    "et un motif 7 suffit, alors qu'en rural il faudrait un motif 16.",
    # 15
    "Voici donc les pistes de correction, chiffrées pour une zone de 1 000 km². En lecture stricte de l'énoncé, un canal pour un utilisateur, il faudrait 154 sites. "
    "En tenant compte du TDMA, 8 time-slots par porteuse, on descend à 20 sites. Avec une sectorisation à 120 degrés en motif 7/21, le S/I monte à 20 dB "
    "et il faut environ 18 sites. C'est la solution que nous recommandons. Hanine va maintenant vous présenter l'outil et le faire fonctionner en direct.",
    # 16
    "Pour conclure : le motif 9 est le seul conforme au seuil de 17 dB. La couverture autoriserait des cellules de 9 km, mais c'est la capacité qui dimensionne "
    "le réseau. Notre recommandation est une architecture sectorisée 7/21 avec des cellules d'environ 2,7 km, soit environ 18 sites pour 1 000 km². "
    "L'outil permet de refaire ce calcul en quelques secondes pour d'autres paramètres. Merci de votre attention, nous sommes prêtes à répondre à vos questions.",
]
assert len(SPEECH) == len(S)
# Répartition de la parole sur 3 oratrices (index = ordre de construction des diapositives).
# La démo tourne sur le PC de Hanine : elle présente l'architecture puis fait la démo.
H, F, Y = TEAM[0], TEAM[1], TEAM[3]
SPEAKER = [H, F, F, F, F, F, H, F, Y, Y, Y, Y, Y, Y, Y, H]
DUR = [30, 45, 45, 50, 60, 50, 50, 60, 50, 50, 70, 45, 50, 50, 60, 45]   # secondes
DEMO_S = 290
for s, sp, who in zip(S, SPEECH, SPEAKER):
    s.notes_slide.notes_text_frame.text = f"[{who}] {sp}"

# Ordre final : l'architecture (construite en 7e) passe juste avant la conclusion -> démo -> conclusion
ORDER = [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 6, 15]
lst = prs.slides._sldIdLst
ids = list(lst)
for el in ids:
    lst.remove(el)
for k in ORDER:
    lst.append(ids[k])
arch = prs.slides[14]
text(arch, 9.5, 9.4, 8.6, 0.6, "Démonstration en direct →", size=24, bold=True, align=PP_ALIGN.CENTER)

dst = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "Presentation_MiniProjet2_Planification_GSM.pptx"
prs.save(dst)

titles = ["Titre", "Contexte et problématique", "Démarche", "Paramètres d'entrée", "Bilan de liaison → rayon",
          "Réutilisation et S/I", "Architecture de l'outil", "Résultats comparatifs N = 3, 7, 9", "Plan cellulaire 7×7",
          "Allocation des canaux", "Validation du critère S/I", "La capacité est le vrai verrou", "Impact de la densité",
          "Impact de l'environnement", "Pistes de correction", "Conclusion"]
total = sum(DUR) + DEMO_S
# La diapositive 1 (ouverture et présentation de l'équipe) est hors répartition :
# les parts portent uniquement sur le contenu (diapositives 2 à 16 + démo).
content = total - DUR[0]
share = {p: 0 for p in (H, F, Y)}
for who, d in list(zip(SPEAKER, DUR))[1:]:
    share[who] += d
share[H] += DEMO_S
md = ["# Discours de présentation — Mini-projet 2", "",
      f"Durée visée : environ {total // 60} min {total % 60:02d} s, démonstration comprise. "
      "Le même texte est dans les notes du présentateur.", "",
      "## Répartition du contenu", "",
      f"La diapositive 1 (ouverture et présentation de l'équipe, {DUR[0]} s) est **hors répartition**. "
      f"Les parts portent sur le contenu : diapositives 2 à 16 et démonstration, soit "
      f"{content // 60} min {content % 60:02d} s.", "",
      "| Oratrice | Contenu | Temps | Part |", "|---|---|---|---|",
      f"| {H} | Diapositive 15 (architecture) + **démonstration en direct** + diapositive 16 (conclusion) | "
      f"{share[H] // 60} min {share[H] % 60:02d} s | {100 * share[H] / content:.0f} % |",
      f"| {F} | Diapositives 2 à 7 : contexte, démarche, paramètres, bilan de liaison, réutilisation et S/I, résultats | "
      f"{share[F] // 60} min {share[F] % 60:02d} s | {100 * share[F] / content:.0f} % |",
      f"| {Y} | Diapositives 8 à 14 : plan 7×7, allocation, validation S/I, capacité, densité, environnement, solutions | "
      f"{share[Y] // 60} min {share[Y] % 60:02d} s | {100 * share[Y] / content:.0f} % |", ""]
for pos, k in enumerate(ORDER, 1):
    md += [f"## Diapositive {pos} — {titles[k]}", "", f"**{SPEAKER[k]}** · ≈ {DUR[k]} s", "", SPEECH[k], ""]
    if k == 6:
        md += ["## ▶ Démonstration en direct (sur le PC de Hanine)", "",
               f"**{H}** · ≈ {DEMO_S // 60} min {DEMO_S % 60:02d} s : suivre `Guide_Demo.md`, étapes 1 à 8.", ""]
(HERE / "Discours_presentation.md").write_text("\n".join(md), encoding="utf-8")
print(f"OK : {dst}")
