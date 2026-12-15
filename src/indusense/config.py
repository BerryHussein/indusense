"""Configuration centrale du code ML (B7) : chemins, graine, pays, horizon.

Règle B7 : **aucun chemin en dur** dans `src/` ni `scripts/`. Tous les chemins partent de `PROJECT_ROOT`, calculé
depuis l'emplacement de ce fichier : le code tourne quel que soit le dossier de lancement (poste du formateur, CI).
Les modules Bronze / Silver / Gold gardent leurs propres constantes (décision B7-Q10).
"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]          # src/indusense/config.py → racine du projet

# Données et modèles (suivis par DVC)
GOLD_FILE = PROJECT_ROOT / "data" / "gold" / "gold.parquet"
MODELS_DIR = PROJECT_ROOT / "models"
MODEL_V1_DIR = MODELS_DIR / "logreg_v1"
MODEL_V2_DIR = MODELS_DIR / "logreg_v2"

# Rapports produits par le B7 (tableaux CSV, emissions.csv, figures)
REPORTS_DIR = PROJECT_ROOT / "reports" / "maintenance"
FIGURES_DIR = REPORTS_DIR / "figures"

# Suivi local (ignorés par Git)
MLFLOW_DB = PROJECT_ROOT / "mlflow.db"
OPTUNA_DB = PROJECT_ROOT / "optuna.db"

# Deep Learning (vision, B6) : MVTec AD, une seule catégorie (B6-Q4 à Q7)
MVTEC_DIR = PROJECT_ROOT / "data" / "mvtec"                 # images hors Git (DVC, B6-Q6)
MVTEC_CATEGORY = "metal_nut"                                # catégorie imposée par la consigne B6
MVTEC_HF_REPO = "MSherbinii/mvtec-ad-metal-nut"             # miroir Hugging Face (jeu de données, pas un modèle)
MVTEC_HF_REVISION = "8db7371c35a94709cbb3e69ac69f80d2716e2f8a"   # commit du miroir (13/11/2025), figé en B6-1
MVTEC_MANIFEST_DIR = PROJECT_ROOT / "data" / "manifests"   # manifestes md5 des images (dans Git)
VISION_MODELS_DIR = MODELS_DIR / "vision"
VISION_REPORTS_DIR = PROJECT_ROOT / "reports" / "vision"
VISION_FIGURES_DIR = VISION_REPORTS_DIR / "figures"
IMG_SIZE = 128
EPOCHS = 200                 # B6-Q17 révisé le 15/12 : 30 époques = 180 pas seulement, modèles non convergés
BATCH_SIZE = 32

# Reproductibilité et mesure
RANDOM_SEED = 0
N_JOBS = 4                      # nombre de threads fixé : même résultat d'une exécution à l'autre
COUNTRY_ISO_CODE = "FRA"        # CodeCarbon hors ligne, mix électrique français (B7-Q6)

# Problème (gold-v1) : un seul horizon disponible (B7-Q1)
HORIZON_DAYS = 7


def set_seed(seed: int) -> None:
    """Change la graine de tout le code ML (option `--seed` des scripts). Les fabriques de modèles et Optuna lisent
    `RANDOM_SEED` au moment de l'appel : il suffit de la changer avant de construire les modèles."""
    global RANDOM_SEED
    RANDOM_SEED = int(seed)
