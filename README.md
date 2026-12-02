# Planification d'un réseau GSM avec Python

Mini-projet 2 du cours **Planification et optimisation des réseaux** (RT5, Dr. M. Afif).

**Équipe :** Hanine BEN AMOR · Farah AYEB · Emna DRIHEM · Yassmine FERJANI

Un outil de planification radio pour un réseau GSM 900. À partir de paramètres modifiables (`params.json`), il :
- calcule le **rayon de cellule** par bilan de liaison et modèle log-distance ;
- calcule la **distance de réutilisation** et le **rapport S/I** pour un motif cellulaire N ;
- estime les **canaux** et les **abonnés** par cellule, et vérifie la capacité ;
- **alloue les 124 canaux** aux groupes de fréquences (allocation contiguë ou entrelacée) ;
- génère et exporte une **carte hexagonale** du réseau, où chaque cellule porte son groupe et sa liste de canaux.

## Résultats principaux

Paramètres de l'énoncé : P_BTS 43 dBm, P_MS 23 dBm, sensibilité −100 dBm, 124 canaux, 900 MHz, n = 3,5, S/I ≥ 17 dB, 20 ab./km², 10 % d'activité.

| Motif N | R (km) | D (km) | S/I (dB) | ≥ 17 dB ? | Canaux / cellule | Abonnés / cellule |
|---|---|---|---|---|---|---|
| 3 | 9,05 | 27,14 | 8,92 | ✗ | 41,33 | 4 252 |
| 7 | 9,05 | 41,45 | 15,36 | ✗ | 17,71 | 4 252 |
| 9 | 9,05 | 47,00 | 17,27 | ✓ | 13,78 | 4 252 |

- **N = 9** est le plus petit motif conforme, avec une marge faible de 0,27 dB.
- **La capacité est le facteur limitant** : 425 utilisateurs actifs pour 13 à 14 canaux par cellule.
- **Recommandation :** sectorisation 3 × 120° (motif 7/21) avec TDMA, soit environ 18 sites pour 1 000 km².

L'analyse complète est dans la présentation (`presentation/`).

![Plan cellulaire 7×7, motif N = 9](outputs/plan_N9_7x7.png)

## Installation

Python 3.10 ou plus récent (Tkinter est inclus dans Python sous Windows).

```bash
pip install -r requirements.txt
```

## Utilisation

```bash
python main.py                              # calcule et exporte tout dans outputs/
python main.py --N 7 --n 4                  # surcharge ponctuelle d'un paramètre
python front_end.py                         # interface graphique (carte interactive)
python -m unittest discover -s tests -v     # 21 tests unitaires
```

## Organisation

```
├── params.json            paramètres d'entrée (valeurs de l'énoncé)
├── back_end.py            calculs : bilan de liaison, réutilisation, S/I, capacité, allocation, grille
├── visualisation.py       carte hexagonale et graphiques (matplotlib)
├── front_end.py           interface graphique Tkinter
├── main.py                exécution en ligne de commande et exports
├── tests/                 tests unitaires
├── outputs/               résultats générés (figures, CSV, JSON, resultats.md)
└── presentation/
    ├── Presentation_MiniProjet2_Planification_GSM.pptx   présentation finale
    └── build_deck.py                                     script de génération de la présentation
```

Le dossier `outputs/` est régénéré par `python main.py`. Le script `build_deck.py` a besoin du modèle de présentation fourni avec l'énoncé, qui n'est pas inclus dans ce dépôt.
