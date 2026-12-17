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

from vision import (ROOT, MIN_SCORE, MIN_AREA, EVAL_CLASSES, analyze, coarse, detect,
                    estimate, group_masks, model, open_image, review)

AREAS = [0.0, 0.004, MIN_AREA, 0.012, 0.016]


def metrics(results, name, label=None):
    tp = fp = fn = exact = 0
    for row in results:
        expected, found = set(row["reference"]), set(row[name])
        if label is not None:
            expected &= {label}
            found &= {label}
        tp += len(expected & found)
        fp += len(found - expected)
        fn += len(expected - found)
        exact += expected == found
    return dict(tp=tp, fp=fp, fn=fn, exact=exact, precision=tp/max(tp+fp, 1),
                recall=tp/max(tp+fn, 1), f1=2*tp/max(2*tp+fp+fn, 1))


def energy_errors(results, truth_path):
    """Score only independently measured meals. Never treat estimates as truth."""
    predicted = {r["photo"]: r["kcal_estimate"] for r in results}
    errors = []
    seen = set()
    with truth_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if not row["measured_kcal"].strip():
                continue
            key = Path(row["image"]).stem
            actual = float(row["measured_kcal"])
            if key not in predicted or key in seen or not np.isfinite(actual) or actual <= 0:
                raise ValueError(f"Invalid or duplicate reference for {key}")
            seen.add(key)
            errors.append((abs(predicted[key] - actual), abs(predicted[key] - actual) / actual))
    if not errors:
        return {"measured_meals": 0}
    mae, mape = np.mean(errors, axis=0)
    return {"measured_meals": len(errors), "mae_kcal": round(float(mae), 2),
            "mape_percent": round(float(mape) * 100, 2)}


def run(directory, truth=None):
    directory.mkdir(parents=True, exist_ok=True)
    with (ROOT / "data" / "labels.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    model()
    warmup = open_image(ROOT / "data" / "images" / rows[0]["image"])
    detect(warmup)
    results = []
    sweep = {a: [] for a in AREAS}
    for row in rows:
        path = ROOT / "data" / "images" / row["image"]
        photo = open_image(path)
        detections, ms = detect(photo)
        summary = analyze(photo, detections, ms)
        # Reuse identical model outputs so the threshold is the only change.
        for a in AREAS:
            keys = group_masks(photo, detections, min_area=a)
            sweep[a].append({"reference": row["labels"].split(), "groups": sorted(coarse(keys))})
        raw = sweep[0][-1]["groups"]
        gated = coarse(item["id"] for item in summary["items"])
        suggested, review_ms = review(photo, summary["items"])
        for candidate in suggested:
            preview = directory / f"{path.stem}-{candidate['id']}.jpg"
            preview.write_bytes(base64.b64decode(candidate["preview"]))
        proposal = gated | coarse(it["id"] for it in suggested)
        top = coarse(d[0] for d in detections[:1])
        shaded = Image.open(io.BytesIO(base64.b64decode(summary["overlay"])))
        pair = Image.new("RGB", (722, 450), "#ffffff")
        for x, image in ((0, photo), (362, shaded)):
            image = ImageOps.contain(image, (360, 450))
            pair.paste(image, (x + (360-image.width)//2, (450-image.height)//2))
        pair.save(directory / (path.stem + ".jpg"), "JPEG", quality=90)
        results.append({"photo": path.stem, "reference": row["labels"].split(),
                        "top_label": detections[0][1] if detections else None,
                        "top1": sorted(top), "all_masks": sorted(raw), "filtered": sorted(gated),
                        "review": sorted(proposal), "extra_ms": round(review_ms, 2),
                        "suggested": sorted(proposal - gated),
                        "inference_ms": round(ms, 2), "kcal_estimate": round(round(estimate(summary["items"])["kcal"], 2)),
                        "items": summary["items"]})
    times = [row["inference_ms"] for row in results]
    both = [row["inference_ms"] + row["extra_ms"] for row in results]
    output = {"images": len(results), "score": MIN_SCORE, "area": MIN_AREA, "median_ms": median(times),
              "p90_ms": round(float(np.percentile(times, 90)), 2),
              "two_pass_ms": round(median(both), 2),
              "metrics": {name: metrics(results, name) for name in ("top1", "all_masks", "filtered", "review")},
              "top_hit_rate": sum(bool(set(r["top1"]) & set(r["reference"])) for r in results) / len(results),
              "per_group": {k: metrics(results, "filtered", k) for k in sorted(EVAL_CLASSES)},
              "per_group_review": {k: metrics(results, "review", k) for k in sorted(EVAL_CLASSES)},
              "sweep": [dict(area=a, **metrics(sweep[a], "groups")) for a in AREAS],
              "energy": energy_errors(results, truth) if truth else {"measured_meals": 0},
              "results": results}
    with (directory / "predictions.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        columns = ["photo", "reference", "top_label", "top1", "all_masks", "filtered",
                   "suggested", "review", "inference_ms", "extra_ms", "kcal_estimate"]
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for r in results:
            writer.writerow({k: " ".join(r[k]) if isinstance(r[k], list) else r[k] for k in columns})
    (directory / "metrics.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in output.items() if k not in ("results","per_group","sweep")}, indent=2))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument("--truth", type=Path, help="Optional CSV with image,measured_kcal columns.")
    args = parser.parse_args()
    run(args.out, args.truth)
