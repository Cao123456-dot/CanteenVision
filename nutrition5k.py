"""Reproducible energy benchmark on the Nutrition5k overhead split. See data/README.md."""
import argparse
import csv
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import time
import urllib.request

import numpy as np

from vision import ROOT, FOODS, open_image, detect, analyze, estimate

BUCKET = "https://storage.googleapis.com/nutrition5k_dataset/nutrition5k_dataset/"
SIZES = {"train": 256, "test": 128}
CATEGORIES = sorted(FOODS)
CACHE = ROOT / "results" / "nutrition5k-cache"
PARAMS = ROOT / "models" / "overhead_ridge.json"
FEATURES = ROOT / "data" / "nutrition5k_features.csv"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(key, cache=CACHE):
    """Cache only complete downloads. An interrupted run can resume."""
    path = cache / key
    if path.is_file():
        return path.read_bytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(BUCKET + key, timeout=40) as stream:
                data = stream.read()
                size = stream.headers.get("Content-Length")
            if not data or (size and len(data) != int(size)):
                raise IOError("Incomplete download")
            part = path.with_suffix(".part")
            part.write_bytes(data)
            part.replace(path)
            return data
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def sample():
    """Use only official split membership, valid targets and a stable ID hash."""
    labels = {}
    for cafe in (1, 2):
        meta = fetch(f"metadata/dish_metadata_cafe{cafe}.csv").decode("utf-8")
        for row in csv.reader(io.StringIO(meta)):
            if row and re.fullmatch(r"dish_[0-9]+", row[0]):
                labels[row[0]] = tuple(map(float, row[1:3]))
    seen = set()
    selected = []
    for split, n in SIZES.items():
        ids = set(fetch(f"dish_ids/splits/depth_{split}_ids.txt").decode().split())
        if seen & ids:
            raise ValueError("Duplicate dish ID across official splits")
        seen.update(ids)
        valid = [i for i in ids if i in labels and all(v > 0 for v in labels[i])]
        print(split, len(ids), "IDs,", len(valid), "positive targets,", n, "selected", flush=True)
        if len(valid) < n:
            raise ValueError("Insufficient valid records")
        for key in sorted(valid, key=lambda s: digest(s.encode()))[:n]:
            selected.append((split, key, *labels[key]))
    return selected


def photo(dish):
    return fetch(f"imagery/realsense_overhead/{dish}/rgb.png")


def extract(out):
    rows = sample()
    with ThreadPoolExecutor(max_workers=6) as pool, out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["split", "dish_id", "kcal", "grams", "sha256", "app_kcal", *CATEGORIES])
        for j, ((split, key, kcal, grams), data) in enumerate(zip(rows, pool.map(photo, [r[1] for r in rows])), 1):
            image = open_image(io.BytesIO(data))
            masks, ms = detect(image)
            items = analyze(image, masks, ms)["items"]
            areas = {item["id"]: item["area"] for item in items}
            writer.writerow([split, key, kcal, grams, digest(data), round(estimate(items)["kcal"], 2),
                             *(areas.get(group, 0) for group in CATEGORIES)])
            if j % 32 == 0:
                print(j, "of", len(rows), "images processed", flush=True)


def load_features(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != sum(SIZES.values()) or len(set(r["dish_id"] for r in rows)) != len(rows):
        raise ValueError("Expected a complete sample with unique dish IDs")
    groups = {s: [r for r in rows if r["split"] == s] for s in SIZES}
    if any(len(groups[s]) != n for s, n in SIZES.items()):
        raise ValueError("Unexpected split counts")
    if {r["sha256"] for r in groups["train"]} & {r["sha256"] for r in groups["test"]}:
        raise ValueError("Identical files in both splits")
    for r in rows:
        values = np.array([r[k] for k in ("kcal", "grams", "app_kcal", *CATEGORIES)], float)
        if (not np.isfinite(values).all() or min(values[:2]) <= 0 or min(values) < 0
                or sum(values[3:]) > 1.001):
            raise ValueError(f"Invalid reference or area for {r['dish_id']}")
    return groups


def arrays(rows):
    # Input uses only disjoint mask fractions. References and weights are never features.
    x = np.array([[r[name] for name in CATEGORIES] for r in rows], dtype=float)
    y = np.array([r["kcal"] for r in rows], dtype=float)
    return x, y


def fit(x, y, penalty=10.0):
    """Fit ridge on the training split. Constant features are neutral."""
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-12] = 1.0
    z = (x - center) / scale
    beta = np.linalg.solve(z.T @ z + penalty * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return dict(penalty=penalty, intercept=float(y.mean()), center=center.tolist(),
                scale=scale.tolist(), beta=beta.tolist())


def predict(x, p):
    z = (x - p["center"]) / p["scale"]
    return np.maximum(0, p["intercept"] + z @ p["beta"])


def errors(predicted, target):
    err = predicted - target
    return {"mae": round(float(np.abs(err).mean()), 2),
            "median_ae": round(float(np.median(np.abs(err))), 2),
            "bias": round(float(err.mean()), 2)}


def train(rows):
    x, y = arrays(rows)
    return {"source": "Nutrition5k depth_train_ids, overhead RGB only",
            "train_count": len(y), "categories": CATEGORIES,
            "constant": float(np.median(y)), "area": fit(x.sum(axis=1, keepdims=True), y),
            "group_areas": fit(x, y)}


def evaluate(groups, params, out):
    if params["categories"] != CATEGORIES:
        raise ValueError("Unexpected feature order")
    x, y = arrays(groups["test"])
    total = x.sum(axis=1, keepdims=True)
    preds = {"train_median": np.full_like(y, params["constant"]),
             "app": np.array([r["app_kcal"] for r in groups["test"]], float),
             "area": predict(total, params["area"]),
             "group_areas": predict(x, params["group_areas"])}
    covered = total[:, 0] > 0
    summary = {"train": len(groups["train"]), "test": len(y), "covered": int(covered.sum()),
               "reference_mean_kcal": round(float(y.mean()), 2),
               "reference_median_grams": float(np.median([float(r["grams"]) for r in groups["test"]])),
               "all_kcal": {k: errors(v, y) for k, v in preds.items()},
               "covered_only_kcal": {k: errors(v[covered], y[covered]) for k, v in preds.items()}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "energy.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    with (out / "energy.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["dish_id", "grams", "covered", "reference_kcal", *preds])
        for j, row in enumerate(groups["test"]):
            writer.writerow([row["dish_id"], row["grams"], int(covered[j]), y[j],
                             *(round(float(v[j]), 6) for v in preds.values())])
    # Reference weights are used only after prediction for the error analysis in Section V.
    grams = np.array([r["grams"] for r in groups["test"]], float)
    with (out / "energy_by_mass.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["mass_band", "count", *[k + "_bias_kcal" for k in preds]])
        for name, band in (("under_150g", grams < 150), ("150_to_under_300g", (grams >= 150) & (grams < 300)),
                           ("at_least_300g", grams >= 300)):
            writer.writerow([name, int(band.sum()), *(errors(v[band], y[band])["bias"] for v in preds.values())])
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--extract", action="store_true", help="Download sampled RGB images and run ONNX first")
    mode.add_argument("--image", type=Path, help="Apply the overhead estimator to a fixed-camera photograph")
    parser.add_argument("--fit", action="store_true", help="Fit fresh parameters from the training rows")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.image:
        if args.fit:
            parser.error("Fit and single-image modes are separate")
        p = json.loads(PARAMS.read_text(encoding="utf-8"))
        image = open_image(args.image)
        masks, ms = detect(image)
        items = analyze(image, masks, ms)["items"]
        areas = {i["id"]: i["area"] for i in items}
        x = np.array([[areas.get(c, 0) for c in p["categories"]]])
        print(json.dumps({"fixed_camera_only": True, "detected": bool(items),
                          "kcal": round(float(predict(x, p["group_areas"])[0]), 2)}))
        return
    src = FEATURES
    if args.extract:
        src = args.out / FEATURES.name
        if src.resolve() == FEATURES.resolve():
            parser.error("Choose a separate output folder to protect the published features")
        extract(src)
    groups = load_features(src)
    if args.extract:
        published = load_features(FEATURES)
        for s in SIZES:
            for row, prior in zip(groups[s], published[s]):
                if any(row[k] != prior[k] for k in ("dish_id", "sha256", "kcal", "grams")):
                    raise ValueError("Source data changed for " + row["dish_id"])
    if args.fit:
        params = train(groups["train"])
        (args.out / PARAMS.name).write_text(json.dumps(params, indent=2) + "\n", encoding="utf-8")
    else:
        params = json.loads(PARAMS.read_text(encoding="utf-8"))
    print(json.dumps(evaluate(groups, params, args.out), indent=2))


if __name__ == "__main__":
    main()
