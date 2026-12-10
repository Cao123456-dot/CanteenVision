"""Reproduce coarse recognition results and save original/mask pairs for the report."""
import argparse
import base64
import csv
import io
import json
from pathlib import Path
from statistics import median

import numpy as np
from PIL import Image, ImageOps

from vision import ROOT, MIN_SCORE, analyze, detect, estimate, group_masks, model, open_image

EVAL_CLASSES = {"rice", "egg", "vegetable", "protein", "tofu", "sauce", "noodles"}
PROTEIN = {"meat", "poultry", "fried", "seafood"}


def coarse(keys):
    return {("protein" if key in PROTEIN else key) for key in keys} & EVAL_CLASSES


def metrics(results, name):
    tp = fp = fn = exact = 0
    for row in results:
        expected, found = set(row["reference"]), set(row[name])
        tp += len(expected & found)
        fp += len(found - expected)
        fn += len(expected - found)
        exact += expected == found
    return dict(tp=tp, fp=fp, fn=fn, exact=exact, precision=tp/max(tp+fp, 1),
                recall=tp/max(tp+fn, 1), f1=2*tp/max(2*tp+fp+fn, 1))


def run(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data" / "labels.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    model()
    warmup = open_image(ROOT / "data" / "images" / rows[0]["image"])
    detect(warmup)
    results = []
    for row in rows:
        path = ROOT / "data" / "images" / row["image"]
        photo = open_image(path)
        detections, ms = detect(photo)
        summary = analyze(photo, detections, ms)
        raw = coarse(group_masks(photo, detections, min_area=0))
        gated = coarse(item["id"] for item in summary["items"])
        top = coarse(d[0] for d in detections[:1])
        shaded = Image.open(io.BytesIO(base64.b64decode(summary["overlay"])))
        pair = Image.new("RGB", (722, 450), "#ffffff")
        for x, image in ((0, photo), (362, shaded)):
            image = ImageOps.contain(image, (360, 450))
            pair.paste(image, (x + (360-image.width)//2, (450-image.height)//2))
        pair.save(directory / (path.stem + ".jpg"), "JPEG", quality=90)
        results.append({"photo": path.stem, "reference": row["labels"].split(),
                        "top1": sorted(top), "all_masks": sorted(raw), "filtered": sorted(gated),
                        "inference_ms": round(ms, 2), "kcal_estimate": round(estimate(summary["items"])["kcal"]),
                        "items": summary["items"]})
    times = [row["inference_ms"] for row in results]
    output = {"images": len(results), "score": MIN_SCORE, "median_ms": median(times),
              "p90_ms": round(float(np.percentile(times, 90)), 2),
              "metrics": {name: metrics(results, name) for name in ("top1", "all_masks", "filtered")},
              "results": results}
    (directory / "metrics.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in output.items() if k != "results"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    run(parser.parse_args().out)
