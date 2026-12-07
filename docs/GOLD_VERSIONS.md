# Versions du Gold

_Une section par version, la plus récente en premier. Chaque version = un commit Git avec les pointeurs `data/gold/*.dvc` + un tag `gold-vN` ; les octets sont dans le cache DVC et la réserve `../dvc_gold_store` (`dvc push`). Fiches générées par `gold.version_card`._

## GOLD-V1 — 07/12/2026

**Décision** : première version du Gold : cible, variables, split et prétraitement validés par les contrôles des phases 1 à 7 (statuts OK) ; base pour un premier modèle.

| Élément | Valeur |
|---------|--------|
| Tag Git | `gold-v1` |
| Code (commit qui a produit les données) | `83241f6` |
| `data/gold/gold.parquet` (DVC md5) | `d415e3c38428b7ccffa3806276a068a4` |
| `data/gold/model/` (DVC md5) | `f0361b0e737bef81f5f43c7f46cb14ee.dir` |
| Exécution Silver | `20261130_172540` |
| Dictionnaire Silver / Gold | 1.1.0 / 1.1.0 |
| Contrats | machine 1.2.0, releves_incidents 1.0.0, telemetry 1.1.0, gold 1.0.0 |
| Cible | arrêt non planifié (dernier incident de la même machine ≤ 24 h avant une maintenance réactive) dans les 7 jours ; une ligne par machine et par jour |
| Période couverte (t) | 02/06/2025 → 09/06/2026 |
| Limite de maturité des labels | 29/05/2026 22:00 UTC |
| Bornes du split | 11/12/2025 et 06/02/2026 (purge 7 j) |
| Lignes | 5595 dont 5040 utilisables ; exclues : label non mûr 270, purge 180, historique < 8 jours (fenêtres incomplètes) 105 |
| Variables | 122 (canonique) ; 141 après encodage (réglages appris sur 2685 lignes de train) |

| Partie | Période (t) | Lignes | Label 0 | Label 1 | Positifs % | Arrêts |
| --- | --- | --- | --- | --- | --- | --- |
| train | 09/06/2025 → 04/12/2025 | 2685 | 2573 | 112 | 4.17 | 16 |
| valid | 11/12/2025 → 30/01/2026 | 765 | 744 | 21 | 2.75 | 3 |
| test | 06/02/2026 → 22/05/2026 | 1590 | 1566 | 24 | 1.51 | 5 |

**Questions et décisions intégrées** : Q02–Q11 (Silver), D5, G-Q1, G-Q2, G-Q3 (client, 30/11/2026).

**Limites connues** : peu d'arrêts (16 / 3 / 5 par partie : métriques à lire par arrêt) ; décalage saisonnier de la température entre le train (été-automne) et le test (hiver-printemps) ; limite de maturité recalculée à chaque version ; une empreinte DVC prouve l'identité du contenu, pas sa justesse.

**Retrouver cette version** : `git switch --detach gold-v1` puis `uv run dvc checkout` (ou `uv run dvc pull` si le cache est vide).
