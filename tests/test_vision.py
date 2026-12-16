"""Tests du squelette DL (B7-7) : ce qui ne dépend pas du framework (score d'anomalie, inventaire MVTec, split)
et le comportement du script tant que B6 n'est pas fait."""

from __future__ import annotations

import importlib.util

import numpy as np
import pandas as pd
import pytest

from indusense import config
from indusense.vision import anomaly, augment, dataset, model, patchcore, train

SCRIPT = config.PROJECT_ROOT / "scripts" / "run_vision_pipeline.py"


# ------------------------------------------------------------------ anomalie (numpy)

def test_carte_erreur_moyenne_sur_les_canaux():
    a = np.zeros((2, 4, 4, 3))
    b = a.copy()
    b[0, 1, 1, :] = 1.0
    m = anomaly.error_map(a, b)
    assert m.shape == (2, 4, 4) and m[0, 1, 1] == 1.0 and m.sum() == 1.0
    with pytest.raises(ValueError):
        anomaly.error_map(a, np.zeros((2, 4, 4)))


def test_score_sensible_a_un_petit_defaut_localise():
    maps = np.zeros((2, 100, 100))
    maps[1, :10, :10] = 1.0                     # 1 % de l'image très mal reconstruite
    s = anomaly.image_scores(maps)
    assert s[0] == 0.0 and s[1] == 1.0          # la moyenne globale (0,01) aurait noyé le défaut


def test_seuil_sur_saines_et_auroc():
    healthy = np.linspace(0, 1, 101)
    thr = anomaly.choose_threshold(healthy, quantile=0.99)
    assert thr == pytest.approx(0.99)
    r = anomaly.evaluate(np.array([0.1, 0.2, 2.0, 3.0]), np.array([0, 0, 1, 1]), thr)
    assert r["AUROC"] == 1.0 and r["défauts détectés"] == 2 and r["fausses alertes"] == 0


def test_heatmap_dans_0_1():
    h = anomaly.heatmap(np.array([[2.0, 4.0], [6.0, 10.0]]))
    assert h.min() == 0.0 and h.max() == 1.0
    assert (anomaly.heatmap(np.ones((2, 2))) == 0).all()


# ------------------------------------------------------------------ inventaire et split MVTec

@pytest.fixture
def fake_mvtec(tmp_path):
    root = tmp_path / "bottle"
    for i in range(10):
        (root / "train" / "good").mkdir(parents=True, exist_ok=True)
        (root / "train" / "good" / f"{i:03d}.png").write_bytes(b"")
    for cls, n in (("good", 3), ("broken", 2)):
        (root / "test" / cls).mkdir(parents=True, exist_ok=True)
        for i in range(n):
            (root / "test" / cls / f"{i:03d}.png").write_bytes(b"")
    (root / "ground_truth" / "broken").mkdir(parents=True)
    for i in range(2):
        (root / "ground_truth" / "broken" / f"{i:03d}_mask.png").write_bytes(b"")
    return root


def test_inventaire_et_controles(fake_mvtec):
    inv = dataset.inventory(fake_mvtec)
    assert len(inv) == 15
    assert inv.loc[inv["classe"] == "broken", "label"].eq(1).all()
    assert inv.loc[inv["classe"] == "good", "label"].eq(0).all()
    assert inv.loc[inv["classe"] == "broken", "masque"].notna().all()
    assert dataset.inventory_checks(inv)["ok"].all()


def test_split_sans_defaut_a_l_apprentissage_et_deterministe(fake_mvtec):
    inv = dataset.inventory(fake_mvtec)
    a, b = dataset.split(inv, seed=0), dataset.split(inv, seed=0)
    assert a["train"].equals(b["train"]) and a["valid"].equals(b["valid"])
    assert (a["train"]["label"] == 0).all() and (a["valid"]["label"] == 0).all()
    assert len(a["valid"]) == 2 and len(a["train"]) == 8
    assert not set(a["train"]["image"]) & set(a["valid"]["image"])
    assert len(a["test"]) == 5


def test_categorie_par_defaut_et_obligatoire(tmp_path, monkeypatch):
    assert dataset.category_dir(None, tmp_path) == tmp_path / "metal_nut"        # B6 : metal_nut
    monkeypatch.setattr(config, "MVTEC_CATEGORY", None)
    with pytest.raises(ValueError):
        dataset.category_dir(None, tmp_path)


def test_plus_aucun_squelette():
    """B6-7 : tout le package vision est écrit ; un appel incomplet est refusé avec une vraie erreur."""
    with pytest.raises(ValueError, match="requis"):
        train.fit(None, None, None, 1, 1)


# ------------------------------------------------------------------ script

@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("run_vision_pipeline", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_options_du_script(script):
    a = script.parse_args([])
    assert (a.epochs, a.img_size, a.batch_size) == (200, 128, 32)
    assert (a.variant, a.loss, a.map) == model.CHOSEN                       # combinaison retenue en B6-8
    assert a.method == "ae"                                                  # B6-Q38 : PatchCore en option
    b = script.parse_args(["--method", "patchcore"])
    assert (b.img_size, b.coreset) == (patchcore.IMG_SIZE, patchcore.CORESET_SHARE)
    for bad in (["--epochs", "0"], ["--img-size", "100"], ["--variant", "C"], ["--method", "x"],
                ["--method", "patchcore", "--img-size", "128"], ["--coreset", "0"]):
        with pytest.raises(SystemExit) as e:
            script.parse_args(bad)
        assert e.value.code == 2


def test_script_s_arrete_proprement_sans_donnees(script, tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        script.main(["--data-dir", str(tmp_path / "absent"), "--no-mlflow", "--no-carbon"])
    assert e.value.code == script.MISSING_PREREQUISITES
    out = capsys.readouterr().out
    assert "[--] données MVTec AD présentes" in out and "il manque" in out


@pytest.fixture
def real_mvtec(tmp_path):
    """Petit jeu MVTec en vraies images PNG : 10 saines d'entraînement, 3 saines et 2 défauts au test, 2 masques."""
    from PIL import Image

    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[:48, :48]
    disk = ((yy - 24) ** 2 + (xx - 24) ** 2) < 15 ** 2
    root = tmp_path / "toy"

    def write(path, defect=False):
        path.parent.mkdir(parents=True, exist_ok=True)
        img = np.full((48, 48, 3), 20, np.uint8)
        img[disk] = 120 + rng.integers(0, 30, (int(disk.sum()), 3))
        if defect:
            img[20:26, 10:30] = 250
        Image.fromarray(img).save(path)

    for i in range(10):
        write(root / "train" / "good" / f"{i:03d}.png")
    for i in range(3):
        write(root / "test" / "good" / f"{i:03d}.png")
    for i in range(2):
        write(root / "test" / "scratch" / f"{i:03d}.png", defect=True)
        m = np.zeros((48, 48), np.uint8)
        m[20:26, 10:30] = 255
        (root / "ground_truth" / "scratch").mkdir(parents=True, exist_ok=True)
        Image.fromarray(m).save(root / "ground_truth" / "scratch" / f"{i:03d}_mask.png")
    return root


def test_pipeline_de_bout_en_bout_et_idempotent(script, real_mvtec, tmp_path):
    pytest.importorskip("torch")
    import json

    argv = ["--category", "toy", "--data-dir", str(real_mvtec.parent), "--epochs", "2", "--img-size", "32",
            "--batch-size", "4", "--no-carbon", "--out-dir", str(tmp_path / "out")]
    first = script.main(argv)
    card = json.loads((first["rapports"] / "run.json").read_text(encoding="utf-8"))
    second = script.main(argv)
    assert card["md5 du modèle"] == second["résumé"]["md5 du modèle"]            # même modèle à l'octet
    assert card["AUROC image"] == second["résumé"]["AUROC image"]
    assert card["défauts"] == 2 and card["saines"] == 3 and card["retenu en B6-8"] is True
    for f in ("test_tableau.csv", "test_par_type.csv", "test_confusion.csv", "heatmaps_test.png"):
        assert (first["rapports"] / f).exists()
    import mlflow

    exp = mlflow.MlflowClient().get_experiment_by_name(train.PIPELINE_EXPERIMENT)
    assert len(mlflow.MlflowClient().search_runs([exp.experiment_id])) == 1          # run remplacé, pas cumulé


def test_pipeline_patchcore_de_bout_en_bout_et_idempotent(script, real_mvtec, tmp_path):
    """B6-14 : `--method patchcore` construit la banque, lit le test, écrit les mêmes sorties que l'AE ; relancé,
    même banque à l'octet et un seul run MLflow."""
    pytest.importorskip("torch")
    if not patchcore.backbone_file().exists():
        pytest.skip("poids absents : dvc pull models/backbones")
    import json

    argv = ["--method", "patchcore", "--category", "toy", "--data-dir", str(real_mvtec.parent), "--no-carbon",
            "--out-dir", str(tmp_path / "out")]
    first = script.main(argv)
    card = json.loads((first["rapports"] / "run.json").read_text(encoding="utf-8"))
    second = script.main(argv)
    assert card["md5 du modèle"] == second["résumé"]["md5 du modèle"] and card["méthode"] == "patchcore"
    assert card["AUROC image"] == second["résumé"]["AUROC image"] and card["img_size"] == patchcore.IMG_SIZE
    assert card["défauts"] == 2 and card["saines"] == 3 and card["réglages de l'article (B6-Q36)"] is True
    for f in ("test_tableau.csv", "test_par_type.csv", "test_confusion.csv", "heatmaps_test.png"):
        assert (first["rapports"] / f).exists()
    import mlflow

    exp = mlflow.MlflowClient().get_experiment_by_name(train.PIPELINE_EXPERIMENT)
    runs = mlflow.MlflowClient().search_runs([exp.experiment_id])
    assert [r.info.run_name for r in runs] == [patchcore.run_name()]


def test_aucune_sortie_reseau_cachee():
    """B6-0 : importer `indusense.vision` coupe la vérification de version d'albumentations (pypi.org) et la
    télémétrie de huggingface_hub, avant tout import de ces bibliothèques."""
    import os

    import indusense.vision  # noqa: F401
    assert os.environ["NO_ALBUMENTATIONS_UPDATE"] == "1"
    assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"


# ------------------------------------------------------------------ téléchargement et manifeste (B6-1)

def test_manifeste_et_verification(fake_mvtec):
    (fake_mvtec / "train" / "good" / "000.png").write_bytes(b"a")
    m = dataset.build_manifest(fake_mvtec)
    assert len(m) == 17 and list(m.columns) == ["fichier", "octets", "md5"]     # 10 + 5 + 2 masques
    assert dataset.verify(fake_mvtec, m)["ok"]
    (fake_mvtec / "train" / "good" / "000.png").write_bytes(b"b")               # fichier modifié
    (fake_mvtec / "train" / "good" / "001.png").unlink()                        # fichier manquant
    v = dataset.verify(fake_mvtec, m)
    assert not v["ok"] and v["modifiés"] == ["train/good/000.png"] and v["manquants"] == ["train/good/001.png"]


def test_revision_figee_et_manifeste_versionne():
    """La source est figée (commit du miroir) et le manifeste attendu est dans le dépôt."""
    assert len(config.MVTEC_HF_REVISION) == 40
    m = dataset.manifest_file()
    assert m.exists() and m.is_relative_to(config.PROJECT_ROOT)
    import pandas as pd
    t = pd.read_csv(m)
    assert len(t) == 428 and t["md5"].str.fullmatch(r"[0-9a-f]{32}").all()


def test_script_telechargement_exige_un_jeu(capsys):
    spec = importlib.util.spec_from_file_location("download_data", config.PROJECT_ROOT / "scripts" / "download_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with pytest.raises(SystemExit) as e:
        mod.parse_args([])
    assert e.value.code == 2
    assert mod.parse_args(["--mvtec"]).revision == config.MVTEC_HF_REVISION


# ------------------------------------------------------------------ chargement, normalisation, géométrie (B6-2)

def _png(path, array, mode):
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(array, mode).save(path)


def test_chargement_normalise_et_masque_binaire(tmp_path):
    import pandas as pd
    rgb = np.zeros((70, 70, 3), dtype=np.uint8)
    rgb[:, 35:] = 255                                            # moitié droite blanche
    mask = np.zeros((70, 70), dtype=np.uint8)
    mask[10:30, 10:30] = 255
    _png(tmp_path / "test" / "bent" / "000.png", rgb, "RGB")
    _png(tmp_path / "ground_truth" / "bent" / "000_mask.png", mask, "L")
    rows = pd.DataFrame({"image": ["test/bent/000.png"], "masque": ["ground_truth/bent/000_mask.png"]})
    img = dataset.load_images(tmp_path, rows, img_size=16)
    assert img.shape == (1, 16, 16, 3) and img.dtype == np.float32
    assert img.min() == 0.0 and img.max() == 1.0
    m = dataset.load_masks(tmp_path, rows.assign(masque=[rows["masque"][0]]), img_size=16)
    assert m.dtype == np.uint8 and set(np.unique(m).tolist()) == {0, 1}           # plus proche voisin : binaire
    none = dataset.load_masks(tmp_path, rows.assign(masque=[None]), img_size=16)
    assert none.max() == 0                                                        # image saine : masque nul


def test_orientation_retrouvee_sur_rotation_connue():
    import cv2
    img = np.zeros((64, 64, 3), dtype=np.float32)
    cv2.rectangle(img, (30, 8), (34, 32), (1, 1, 1), -1)                          # « aiguille » vers le haut
    cv2.circle(img, (32, 32), 6, (0.6, 0.6, 0.6), -1)
    rot = cv2.warpAffine(img, cv2.getRotationMatrix2D((31.5, 31.5), 60, 1.0), (64, 64))
    a = dataset.orientations(np.stack([img, rot]))
    assert a[0] == 0 and abs(a[1] - 60) <= 2


def test_geometrie_piece_centree():
    img = np.zeros((1, 64, 64, 3), dtype=np.float32)
    img[0, 22:42, 22:42] = 1.0
    g = dataset.geometry(img).iloc[0]
    assert abs(g["décalage x (%)"]) < 1 and abs(g["décalage y (%)"]) < 1
    assert g["surface (%)"] == pytest.approx(100 * 400 / 4096)


@pytest.mark.skipif(not (config.MVTEC_DIR / "metal_nut" / "train" / "good").is_dir(),
                    reason="images MVTec absentes (uv run dvc pull)")
def test_donnees_reelles_preparees():
    prep = dataset.prepare()
    assert {k: v.shape[0] for k, v in prep["images"].items()} == {"train": 176, "valid": 44, "test": 115}
    assert dataset.prepare_checks(prep)["ok"].all()


# ------------------------------------------------------------------ augmentation (B6-3)

def _nut_like(n=6, size=64):
    import cv2
    imgs = np.full((n, size, size, 3), 0.08, dtype=np.float32)
    for k in range(n):
        cv2.circle(imgs[k], (size // 2, size // 2), size // 3, (0.7, 0.75, 0.7), -1)
        cv2.rectangle(imgs[k], (size // 2 - 2, 4), (size // 2 + 2, size // 2), (0.9, 0.9, 0.9), -1)
    return imgs


def test_augmentation_reproductible_et_sans_transformation_ecartee():
    imgs = _nut_like()
    aug = augment.make_augmenter(img_size=64, background=augment.background_color(imgs))
    chk = augment.augmentation_checks(imgs, aug, seed=0)
    assert chk["ok"].all(), chk
    assert augment.transform_names(aug) == ["Affine", "RandomBrightnessContrast"]
    assert augment.ROTATE == (-180, 180)                         # décision Q8 révisée le 15/12


def test_augmentation_copies_et_plage():
    imgs = _nut_like(3)
    out = augment.augment_images(imgs, augment.make_augmenter(img_size=64), copies=4, seed=1)
    assert out.shape == (12, 64, 64, 3) and out.dtype == np.float32
    assert out.min() >= 0 and out.max() <= 1


def test_fond_mesure_sur_pixels_sombres():
    imgs = _nut_like(2)
    assert augment.background_color(imgs) == pytest.approx((0.08, 0.08, 0.08), abs=1e-6)


# ------------------------------------------------------------------ environnement PyTorch (B6-5)

def _un_pas_d_entrainement(seed: int):
    torch = pytest.importorskip("torch")
    model.setup_torch(seed)
    net = torch.nn.Sequential(torch.nn.Conv2d(3, 8, 3, 2, 1), torch.nn.ReLU(),
                              torch.nn.ConvTranspose2d(8, 3, 3, 2, 1, output_padding=1), torch.nn.Sigmoid())
    x = torch.rand(4, 3, 32, 32)
    opt = torch.optim.Adam(net.parameters(), 1e-3)
    for _ in range(3):
        opt.zero_grad()
        loss = ((net(x) - x) ** 2).mean()
        loss.backward()
        opt.step()
    return torch.cat([p.detach().flatten() for p in net.parameters()])


def test_pytorch_reproductible():
    """Même graine → mêmes poids à l'identique après entraînement ; autre graine → poids différents."""
    torch = pytest.importorskip("torch")
    a, b, c = _un_pas_d_entrainement(0), _un_pas_d_entrainement(0), _un_pas_d_entrainement(1)
    assert torch.equal(a, b) and not torch.equal(a, c)
    assert torch.are_deterministic_algorithms_enabled() and torch.get_num_threads() == model.THREADS


def test_pytorch_version_processeur():
    torch = pytest.importorskip("torch")
    assert torch.__version__.startswith("2.15.0")


# ------------------------------------------------------------------ auto-encodeur (B6-6)

def test_autoencodeur_formes_sortie_et_parametres():
    torch = pytest.importorskip("torch")
    for key, n_params, ratio in (("A", 186_371, 1.5), ("B", 48_011, 24.0)):
        net = model.make_autoencoder(128, filters=key)
        out = net(torch.rand(2, 3, 128, 128))
        assert out.shape == (2, 3, 128, 128) and out.min() >= 0 and out.max() <= 1      # sortie sigmoïde
        assert model.parameter_count(net) == n_params
        assert model.compression_ratio(net) == ratio
    s = model.summary(net)
    assert list(s["type"]).count("Conv2d") == 3 and list(s["type"]).count("ConvTranspose2d") == 3
    assert s["paramètres"].sum() == 48_011 and s.iloc[-1]["type"] == "Sigmoid"
    with pytest.raises(ValueError):
        model.make_autoencoder(100)                                  # pas divisible par 8


def test_autoencodeur_meme_graine_memes_poids():
    torch = pytest.importorskip("torch")
    a, b = model.make_autoencoder(64, seed=0), model.make_autoencoder(64, seed=0)
    c = model.make_autoencoder(64, seed=1)
    flat = lambda n: torch.cat([p.flatten() for p in n.parameters()])          # noqa: E731
    assert torch.equal(flat(a), flat(b)) and not torch.equal(flat(a), flat(c))


@pytest.mark.filterwarnings("ignore:(?s).*skimage2")      # annonce de scikit-image 0.27 (future API), sans effet ici
def test_ssim_identique_a_scikit_image():
    pytest.importorskip("torch")
    from skimage.metrics import structural_similarity

    rng = np.random.default_rng(0)
    x = rng.random((2, 48, 48, 3))
    y = np.clip(x + rng.normal(0, 0.1, x.shape), 0, 1)
    ours = model.ssim(model.to_tensor(x).double(), model.to_tensor(y).double()).numpy()
    ref = [structural_similarity(x[i], y[i], channel_axis=-1, data_range=1, gaussian_weights=True, sigma=1.5,
                                 use_sample_covariance=False) for i in range(2)]
    assert np.allclose(ours, ref, atol=1e-8)
    same = model.to_tensor(x)
    assert float(model.ssim(same, same).min()) == pytest.approx(1.0, abs=1e-5)
    assert model.ssim_map(same, same, same_size=True).shape == (2, 3, 48, 48)


def test_pertes_et_conversions():
    torch = pytest.importorskip("torch")
    x = np.random.default_rng(1).random((2, 16, 16, 3)).astype(np.float32)
    t = model.to_tensor(x)
    assert t.shape == (2, 3, 16, 16) and np.array_equal(model.to_numpy(t), x)
    for name in model.LOSSES:
        loss = model.make_loss(name)
        assert float(loss(t, t)) == pytest.approx(0.0, abs=1e-5)
        assert float(loss(torch.zeros_like(t), t)) > 0
    with pytest.raises(ValueError):
        model.make_loss("l1")


def test_prerequis_variante_a_choisir():
    """B6-7 : l'entraînement est écrit ; le pipeline attend encore la variante retenue en B6-8."""
    checks = {c["prérequis"]: c["ok"] for c in train.prerequisites("metal_nut", None)}
    assert checks["entraînement écrit (vision/train.py, B6)"] is True
    assert checks["variante retenue (model.CHOSEN, B6-8)"] is (model.CHOSEN is not None)



def test_figure_du_goulot(tmp_path):
    pytest.importorskip("torch")
    import matplotlib

    matplotlib.use("Agg")
    from indusense.vision import figures

    s = {k: model.summary(model.make_autoencoder(32, filters=k)) for k in model.VARIANTS}
    f = figures.save(figures.bottleneck_figure(s, input_values=3 * 32 * 32), "goulot.png", tmp_path)
    assert f.exists() and f.stat().st_size > 0


# ------------------------------------------------------------------ entraînement (B6-7)

def _petit_prep(tmp_path, n_train=8, n_valid=4, size=32):
    rng = np.random.default_rng(0)
    imgs = lambda n: (0.1 + 0.6 * rng.random((n, size, size, 3))).astype(np.float32)      # noqa: E731
    return {"root": tmp_path / "metal_nut", "img_size": size,
            "images": {"train": imgs(n_train), "valid": imgs(n_valid), "test": imgs(2)}}


def test_entrainement_reproductible_et_meilleure_epoque(tmp_path):
    torch = pytest.importorskip("torch")
    prep = _petit_prep(tmp_path)
    runs = []
    for _ in range(2):
        net = model.make_autoencoder(32, filters="B", seed=0)
        aug = augment.make_augmenter(32, 0)
        h = train.fit(net, prep["images"]["train"], prep["images"]["valid"], epochs=3, batch_size=4, seed=0,
                      loss="mse", augmenter=aug)
        runs.append((h, torch.cat([p.flatten() for p in net.parameters()])))
    (h1, w1), (h2, w2) = runs
    assert torch.equal(w1, w2) and h1["perte validation"].equals(h2["perte validation"])
    assert list(h1.columns[:5]) == ["époque", "perte train", "perte validation", "MSE validation", "SSIM validation"]
    assert h1["meilleure"].sum() == 1
    assert h1.loc[h1["meilleure"], "perte validation"].iloc[0] == h1["perte validation"].min()
    with pytest.raises(ValueError):
        train.fit(net, prep["images"]["train"], prep["images"]["valid"], epochs=0, batch_size=4)


def test_reconstruction_sauvegarde_et_rechargement(tmp_path):
    pytest.importorskip("torch")
    prep = _petit_prep(tmp_path)
    out = train.train_variant("B", "ssim", prep, epochs=2, batch_size=4, seed=0, use_mlflow=False,
                              use_carbon=False, models_dir=tmp_path / "models", reports_dir=tmp_path / "reports")
    r = out["résultat"]
    assert r["run"] == "ae-B-ssim" and r["paramètres"] == 48_011 and 1 <= r["meilleure époque"] <= 2
    rec = train.reconstruct(out["modèle"], prep["images"]["valid"])
    assert rec.shape == prep["images"]["valid"].shape and rec.min() >= 0 and rec.max() <= 1
    net, card = train.load(out["fichiers"]["model"].parent)
    assert card["run"] == "ae-B-ssim" and card["architecture"]["filters"] == [32, 64, 8]
    assert np.array_equal(train.reconstruct(net, prep["images"]["valid"]), rec)          # mêmes poids rechargés
    assert (tmp_path / "reports" / train.TRAINING_DIR / "ae-B-ssim_historique.csv").exists()


def test_run_mlflow_enregistre_et_remplace(tmp_path):
    """Le run MLflow s'écrit réellement (noms de paramètres acceptés) et une relance le remplace."""
    pytest.importorskip("torch")
    mlflow = pytest.importorskip("mlflow")
    prep = _petit_prep(tmp_path)
    kw = dict(epochs=2, batch_size=4, seed=0, use_carbon=False, models_dir=tmp_path / "models",
              reports_dir=tmp_path / "reports", mlflow_root=tmp_path)
    first = train.train_variant("B", "mse", prep, **kw)["résultat"]["run MLflow"]
    second = train.train_variant("B", "mse", prep, **kw)["résultat"]["run MLflow"]
    client = mlflow.MlflowClient()
    exp = client.get_experiment_by_name(train.VISION_EXPERIMENT)
    runs = client.search_runs([exp.experiment_id])
    assert [r.info.run_id for r in runs] == [second] and first != second
    run = runs[0]
    assert run.data.params["learning_rate"] == "0.001" and run.data.params["loss"] == "mse"
    assert len(client.get_metric_history(second, "valid_loss")) == 2



# ------------------------------------------------------------------ faux défauts, score, seuil, choix (B6-8)

def _ecrous(n=4, size=64):
    """Disques clairs sur fond sombre (pièces factices), avec un peu de texture."""
    yy, xx = np.mgrid[:size, :size]
    disk = ((yy - size / 2) ** 2 + (xx - size / 2) ** 2) < (size * 0.35) ** 2
    rng = np.random.default_rng(0)
    out = np.full((n, size, size, 3), 0.08, np.float32)
    out[:, disk] = 0.55 + 0.1 * rng.random((n, int(disk.sum()), 3))
    return out


def test_faux_defauts_sur_la_piece_et_reproductibles():
    from indusense.vision import synthetic

    imgs = _ecrous()
    a, b = synthetic.validation_set(imgs, seed=0), synthetic.validation_set(imgs, seed=0)
    assert np.array_equal(a["images"], b["images"]) and np.array_equal(a["masks"], b["masks"])
    rows = a["rows"]
    assert list(rows["type"].value_counts().sort_index()) == [4, 4, 4, 4]          # saine + 3 faux défauts
    assert (rows["label"] == (rows["type"] != "saine")).all()
    defects = rows["label"] == 1
    assert (a["masks"][defects.to_numpy()].reshape(defects.sum(), -1).sum(1) >= 5).all()
    assert a["masks"][~defects.to_numpy()].sum() == 0
    assert np.array_equal(a["images"][:4], imgs)                                     # les saines restent intactes
    nut = imgs.mean(-1) > 0.25
    for i in np.flatnonzero(defects):
        assert (a["masks"][i] & ~nut[rows["image"].iloc[i]]).sum() <= a["masks"][i].sum() * 0.5   # surtout sur la pièce


def test_carte_ssim_pixel_auroc_et_courbe_du_seuil():
    pytest.importorskip("torch")
    imgs = _ecrous(2, 32)
    rec = imgs.copy()
    rec[0, 10:14, 10:14] = 0.9                                                       # un défaut localisé
    m = anomaly.error_map(imgs, rec, kind="ssim")
    assert m.shape == (2, 32, 32) and m[1].max() < 1e-6 and m[0, 10:14, 10:14].mean() > m[0].mean()
    mask = np.zeros((2, 32, 32), np.uint8)
    mask[0, 10:14, 10:14] = 1
    assert anomaly.pixel_auroc(anomaly.error_map(imgs, rec), mask) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        anomaly.error_map(imgs, rec, kind="l1")
    c = anomaly.threshold_curve(np.array([0.1, 0.2, 0.3, 0.8, 0.9]), np.array([0, 0, 0, 1, 1]))
    assert c["défauts détectés"].is_monotonic_decreasing and c["fausses alertes"].is_monotonic_decreasing


def test_regle_de_choix_et_egalite():
    t = pd.DataFrame({"run": ["ae-A-ssim", "ae-A-mse", "ae-B-mse", "ae-B-ssim"], "carte": ["mse"] * 4,
                      "paramètres": [186_371, 186_371, 48_011, 48_011], "AUROC image": [0.80, 0.70, 0.65, 0.60]})
    assert train.choose_run(t) == ("ae-A-ssim", "mse")
    t.loc[2, "AUROC image"] = 0.795                                                  # à moins de 0,01 : la moins chère
    assert train.choose_run(t) == ("ae-B-mse", "mse")


def test_variante_retenue_avant_le_test():
    assert model.CHOSEN == ("A", "ssim", "mse")
    assert model.CHOSEN[0] in model.VARIANTS and model.CHOSEN[1] in model.LOSSES and model.CHOSEN[2] in anomaly.MAP_KINDS


# ------------------------------------------------------------------ évaluation finale (B6-9)

def test_bootstrap_et_matrice_de_confusion():
    scores = np.array([0.1, 0.2, 0.3, 0.35, 0.6, 0.7, 0.8, 0.25])
    labels = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    low, high = anomaly.bootstrap_auroc(scores, labels, n=300)
    assert 0 <= low <= high <= 1
    m = anomaly.confusion(scores, labels, threshold=0.5)
    assert m.to_numpy().tolist() == [[4, 0], [1, 3]] and m.to_numpy().sum() == 8


def test_evaluation_du_test_seuil_pris_sur_la_validation(tmp_path):
    pytest.importorskip("torch")
    prep = _petit_prep(tmp_path, n_valid=6, size=32)
    test = prep["images"]["test"] = np.concatenate([prep["images"]["valid"][:3], prep["images"]["valid"][:3]])
    test[3:, 8:14, 8:14] = 1.0                                                   # 3 « défauts » nets
    prep["rows"] = {"test": pd.DataFrame({"image": range(6), "classe": ["good"] * 3 + ["scratch"] * 3,
                                          "label": [0] * 3 + [1] * 3})}
    prep["test_masks"] = np.zeros((6, 32, 32), np.uint8)
    prep["test_masks"][3:, 8:14, 8:14] = 1
    net = model.make_autoencoder(32, filters="B", seed=0)
    ev = train.evaluate_test({"ae-B-mse": net}, prep, map_kinds=("mse",), bootstrap=50)
    row = ev["table"].iloc[0]
    _, valid_scores = train.image_scores_for(net, prep["images"]["valid"], "mse")
    assert row["seuil (validation)"] == pytest.approx(anomaly.choose_threshold(valid_scores))   # pas le test
    assert row["défauts"] == 3 and row["saines"] == 3 and 0 <= row["AUROC image"] <= 1
    assert set(ev["by_type"]["classe"]) == {"good", "scratch"}
    assert train.chosen_key() == ("ae-A-ssim", "mse")


def test_figures_heatmaps_et_confusion(tmp_path):
    import matplotlib

    matplotlib.use("Agg")
    from indusense.vision import figures

    imgs = _ecrous(2, 32)
    maps, masks = np.random.default_rng(0).random((2, 32, 32)), np.zeros((2, 32, 32), np.uint8)
    masks[1, 5:9, 5:9] = 1
    f1 = figures.save(figures.heatmaps(imgs, imgs, maps, masks, [0, 1], ["saine", "défaut"]), "h.png", tmp_path)
    m = anomaly.confusion(np.array([0.1, 0.9]), np.array([0, 1]), 0.5)
    f2 = figures.save(figures.confusion_figure(m), "c.png", tmp_path)
    assert f1.stat().st_size > 0 and f2.stat().st_size > 0
    fig = figures.heatmaps(imgs, None, maps, masks, [0, 1], ["saine", "défaut"], map_title="carte PatchCore")
    assert len(fig.axes) == 2 * 3 + 1                          # sans reconstruction : 3 colonnes + la barre


# ------------------------------------------------------------------ PatchCore : réseau pré-entraîné (B6-11)

def test_poids_du_reseau_verifies(tmp_path):
    """Fichier absent → message qui dit quoi faire ; fichier modifié → refusé (empreinte SHA-256)."""
    with pytest.raises(FileNotFoundError, match="dvc pull"):
        patchcore.check_backbone(backbones_dir=tmp_path)
    patchcore.backbone_file(backbones_dir=tmp_path).write_bytes(b"faux poids")
    with pytest.raises(ValueError, match="SHA-256"):
        patchcore.backbone(backbones_dir=tmp_path)


def test_reseau_pre_entraine_charge_sans_reseau(monkeypatch):
    """B6-Q28 : après le téléchargement unique, le réseau se charge depuis models/backbones/ sans aucune sortie
    réseau ; il est figé et donne les grilles de patchs attendues (28 × 28 et 14 × 14 pour une image 224)."""
    torch = pytest.importorskip("torch")
    if not patchcore.backbone_file().exists():
        pytest.skip("poids absents : dvc pull models/backbones")
    import socket

    def interdit(*a, **k):
        raise AssertionError("sortie réseau interdite")
    monkeypatch.setattr(socket.socket, "connect", interdit)
    monkeypatch.setattr(socket, "create_connection", interdit)
    net = patchcore.backbone()
    assert sum(p.numel() for p in net.parameters()) == patchcore.BACKBONES["wide_resnet50_2"]["paramètres"]
    assert not net.training and not any(p.requires_grad for p in net.parameters())
    shapes = {}
    for name in patchcore.LAYERS:
        getattr(net, name).register_forward_hook(lambda m, i, o, name=name: shapes.__setitem__(name, tuple(o.shape)))
    with torch.no_grad():
        net(torch.zeros(1, 3, 224, 224))
    assert shapes == {"layer2": (1, 512, 28, 28), "layer3": (1, 1024, 14, 14)}


# ------------------------------------------------------------------ PatchCore : banque, coreset, score (B6-12)

@pytest.fixture(scope="module")
def wrn():
    pytest.importorskip("torch")
    if not patchcore.backbone_file().exists():
        pytest.skip("poids absents : dvc pull models/backbones")
    return patchcore.backbone()


def test_coreset_reproductible_et_couvrant():
    torch = pytest.importorskip("torch")
    g = torch.Generator().manual_seed(0)
    feats = torch.randn(500, 16, generator=g)
    a, b, c = patchcore.coreset(feats, 0.1, 0), patchcore.coreset(feats, 0.1, 0), patchcore.coreset(feats, 0.1, 1)
    assert len(a) == 50 and len(set(a)) == 50 and np.array_equal(a, b) and not np.array_equal(a, c)
    assert np.array_equal(patchcore.coreset(feats, 1.0, 0), np.arange(500))
    # un point isolé, loin de tous les autres, est forcément gardé (glouton « point le plus éloigné »)
    feats[123] = 100.0
    assert 123 in patchcore.coreset(feats, 0.05, 0)


def test_patchcore_score_nul_sur_la_banque_et_defaut_qui_ressort(wrn):
    rng = np.random.default_rng(0)
    imgs = (0.4 + 0.05 * rng.standard_normal((4, 64, 64, 3))).clip(0, 1).astype(np.float32)
    bank = patchcore.fit(imgs, wrn, share=1.0, seed=0)
    assert bank["grille"] == (8, 8) and bank["patchs"] == 4 * 64 and bank["banque"].shape == (256, patchcore.EMBED_DIM)
    same = patchcore.score(bank, imgs, wrn)
    odd = imgs[:1].copy()
    odd[0, 40:56, 8:24] = (0.9, 0.1, 0.1)                         # tache rouge dans le coin bas gauche
    bad = patchcore.score(bank, odd, wrn)
    assert same["cartes"].shape == (4, 64, 64) and same["patchs"].shape == (4, 8, 8)
    assert same["scores"].max() < 0.05 * bad["scores"][0]          # image de la banque : score quasi nul
    y, x = np.unravel_index(bad["cartes"][0].argmax(), (64, 64))
    assert y >= 32 and x < 32                                     # la carte pointe la tache


def test_patchcore_sauvegarde_relue_et_taille_imposee(wrn, tmp_path):
    torch = pytest.importorskip("torch")
    imgs = np.full((2, 64, 64, 3), 0.5, np.float32)
    bank = patchcore.fit(imgs, wrn, share=0.5, seed=0)
    saved = patchcore.save(bank, tmp_path, {"run": "essai"})
    again, card = patchcore.load(tmp_path)
    assert torch.equal(again["banque"], bank["banque"]) and again["grille"] == bank["grille"]
    assert card["run"] == "essai" and card["banque"]["sha256 du réseau"].startswith("95faca4d") and saved["bank_md5"]
    with pytest.raises(ValueError, match="224"):
        patchcore.build({"img_size": 128, "root": tmp_path, "images": {}}, use_mlflow=False, use_carbon=False)
    with pytest.raises(ValueError, match="requises"):
        patchcore.fit(None, wrn)


def test_patchcore_lecture_du_test_seuil_pris_sur_la_validation(wrn):
    """B6-13 : le seuil vient des saines de validation, jamais du test ; tableaux au format de l'auto-encodeur."""
    rng = np.random.default_rng(0)
    healthy = lambda n: (0.4 + 0.05 * rng.standard_normal((n, 64, 64, 3))).clip(0, 1).astype(np.float32)
    train_imgs, valid, test = healthy(4), healthy(4), healthy(4)
    test[2:, 40:56, 8:24] = (0.9, 0.1, 0.1)                             # 2 défauts (tache rouge)
    masks = np.zeros((4, 64, 64), np.uint8)
    masks[2:, 40:56, 8:24] = 1
    rows = pd.DataFrame({"image": [f"{i}.png" for i in range(4)], "classe": ["good", "good", "color", "color"],
                         "label": [0, 0, 1, 1]})
    prep = {"images": {"valid": valid, "test": test}, "rows": {"test": rows}, "test_masks": masks}
    bank = patchcore.fit(train_imgs, wrn, share=1.0, seed=0)
    ev = patchcore.evaluate_test(bank, prep, wrn, bootstrap=50)
    valid_scores = patchcore.score(bank, valid, wrn)["scores"]
    assert ev["threshold"] == pytest.approx(anomaly.choose_threshold(valid_scores))
    row = ev["table"].iloc[0]
    assert row["AUROC image"] == 1.0 and row["défauts détectés"] == 2 and row["défauts"] == 2 and row["saines"] == 2
    assert set(ev["by_type"]["classe"]) == {"good", "color"} and ev["maps"].shape == (4, 64, 64)
