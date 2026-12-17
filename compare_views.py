"""Compare test-time views on the same labeled meals, without training or tuning."""
import argparse
import csv
import json
from pathlib import Path

from PIL.Image import Transpose

from evaluate import metrics
from vision import ROOT, coarse, detect, group_masks, open_image

VIEWS = {
    "mirror": Transpose.FLIP_LEFT_RIGHT,
    "rotate_90": Transpose.ROTATE_90,
    "rotate_180": Transpose.ROTATE_180,
    "rotate_270": Transpose.ROTATE_270,
}


def predict(photo):
    detections, _ = detect(photo)
    return coarse(group_masks(photo, detections))


def check_selection(rows):
    """Check whether any single meal drives the view choice at a two-pass budget."""
    candidates = ("first", *VIEWS)
    folds = []
    for i, held in enumerate(rows):
        remaining = rows[:i] + rows[i + 1:]
        scores = {key: metrics(remaining, key)["f1"] for key in candidates}
        # Deterministic ties favor the first entry, starting with no extra inference.
        best = max(candidates, key=scores.get)
        folds.append({"photo": held["photo"], "selection_f1": scores, "view": best,
                      "prediction": held[best], "reference": held["reference"]})
    return {"folds": folds, "pooled": metrics(folds, "prediction")}


def run(path):
    rows = []
    with (ROOT / "data/labels.csv").open(encoding="utf-8", newline="") as labels:
        for entry in csv.DictReader(labels):
            photo = open_image(ROOT / "data/images" / entry["image"])
            first = predict(photo)
            row = {"photo": Path(entry["image"]).stem, "reference": entry["labels"].split(),
                   "first": sorted(first)}
            combined = set(first)
            for name, operation in VIEWS.items():
                # Report the union with the upright prediction, before user edits.
                more = predict(photo.transpose(operation))
                row[name] = sorted(first | more)
                combined.update(more)
            row["all_five"] = sorted(combined)
            rows.append(row)

    scores = {key: metrics(rows, key) for key in ("first", *VIEWS, "all_five")}
    path.parent.mkdir(exist_ok=True, parents=True)
    selection = check_selection(rows)
    path.write_text(json.dumps({"metrics": scores, "meals": rows,
                                "leave_one_out": selection}, indent=2),
                    encoding="utf-8")
    print("Leave-one-out choices:", ", ".join(f["view"] for f in selection["folds"]))
    for name, m in scores.items():
        print(f"{name:14} TP={m['tp']:2} FP={m['fp']:2} FN={m['fn']:2} "
              f"P={m['precision']:.1%} R={m['recall']:.1%} F1={m['f1']:.1%}")
    return scores


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "views.json")
    run(parser.parse_args().out)
