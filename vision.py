"""ONNX instance segmentation and transparent portion estimation."""
import argparse
import ast
import base64
import csv
import io
import json
import time
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "food.onnx"
SIZE = 768
MIN_SCORE = 0.18
MIN_AREA = 0.008
IOU = 0.50
Image.MAX_IMAGE_PIXELS = 24_000_000
register_heif_opener()

with (ROOT / "nutrition.csv").open(encoding="utf-8", newline="") as handle:
    FOODS = {row["id"]: row for row in csv.DictReader(handle)}
for food in FOODS.values():
    for field in ("kcal", "protein", "fat", "carbs", "density", "portion"):
        food[field] = float(food[field])

CLASS_GROUPS = {
    3: "starch", 18: "tofu", 21: "tofu", 24: "egg",
    **dict.fromkeys(range(25, 46), "fruit"),
    46: "meat", 47: "meat", 48: "poultry", 49: "meat", 50: "fried",
    51: "meat", 52: "sauce", **dict.fromkeys(range(53, 57), "seafood"),
    57: "soup", 58: "bread", 59: "starch", 60: "bread",
    62: "bread", 63: "bread", 64: "noodles", 65: "noodles", 66: "rice",
    68: "tofu", **dict.fromkeys(range(69, 103), "vegetable"),
}
CLASS_GROUPS[70] = "starch"


@lru_cache(maxsize=1)
def model():
    if not MODEL.is_file():
        raise FileNotFoundError("请先运行 python setup_model.py 下载模型。")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(MODEL), options, providers=["CPUExecutionProvider"])
    names = ast.literal_eval(session.get_modelmeta().custom_metadata_map["names"])
    return session, names


def open_image(source):
    """Decode, orient and cap working image size before inference."""
    with Image.open(source) as original:
        if original.width * original.height > Image.MAX_IMAGE_PIXELS:
            raise ValueError("请选择 2400 万像素以下的照片。")
        image = ImageOps.exif_transpose(original).convert("RGB")
        image.thumbnail((1050, 1050), Image.Resampling.LANCZOS)
    return image


def detect(image, score=MIN_SCORE):
    session, names = model()
    width, height = image.size
    scale = SIZE / max(width, height)
    w, h = max(1, round(width * scale)), max(1, round(height * scale))
    x, y = (SIZE - w) // 2, (SIZE - h) // 2
    canvas = np.full((SIZE, SIZE, 3), 114, dtype=np.uint8)
    canvas[y:y + h, x:x + w] = cv2.resize(np.asarray(image), (w, h))
    tensor = np.ascontiguousarray(canvas.transpose(2, 0, 1)[None], dtype=np.float32) / 255
    start = time.perf_counter()
    prediction, prototype = session.run(None, {"images": tensor})
    elapsed = (time.perf_counter() - start) * 1000
    rows = prediction[0].T
    scores = rows[:, 4:4 + len(names)]
    ids = scores.argmax(1)
    maxima = scores.max(1)
    keep = np.flatnonzero(maxima >= score)
    keep = keep[np.isin(ids[keep], list(CLASS_GROUPS))]
    if not len(keep):
        return [], elapsed
    xywh = rows[keep, :4].copy()
    xywh[:, :2] -= xywh[:, 2:] / 2
    boxes = xywh.tolist()
    # Suppress duplicate boxes for each model label without removing overlapping foods.
    chosen = []
    for label in np.unique(ids[keep]):
        subset = np.flatnonzero(ids[keep] == label)
        result = cv2.dnn.NMSBoxes(
            [boxes[i] for i in subset], maxima[keep[subset]].tolist(), score, IOU
        )
        chosen.extend(subset[np.asarray(result, dtype=int).reshape(-1)].tolist())
    chosen.sort(key=lambda index: float(maxima[keep[index]]), reverse=True)
    masks = []
    proto = prototype[0]
    for idx in chosen[:45]:
        row = keep[idx]
        bx, by, bw, bh = boxes[idx]
        values = rows[row, -proto.shape[0]:] @ proto.reshape(proto.shape[0], -1)
        logits = cv2.resize(values.reshape(proto.shape[1:]), (SIZE, SIZE))
        # Threshold at logit zero (sigmoid 0.5), crop to the instance box and undo padding.
        ys, xs = np.ogrid[y:y + h, x:x + w]
        mask = (logits[y:y + h, x:x + w] > 0) & (xs >= bx) & (xs < bx + bw)
        mask &= (ys >= by) & (ys < by + bh)
        mask = cv2.resize(mask.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST).astype(bool)
        if mask.any():
            label = int(ids[row])
            masks.append((CLASS_GROUPS[label], names[label].strip(), float(maxima[row]), mask))
    return masks, elapsed


def group_masks(image, masks, min_area=MIN_AREA):
    w, h = image.size
    groups = {}
    used = np.zeros((h, w), dtype=bool)
    for key, label, score, mask in masks:
        if mask.mean() < min_area:
            continue
        # Assign each pixel to the highest scoring instance exactly once.
        fresh = mask & ~used
        if fresh.mean() < min_area:
            continue
        used |= fresh
        if key not in groups:
            groups[key] = {"mask": fresh, "labels": {label}, "score": score}
        else:
            group = groups[key]
            group["mask"] |= fresh
            group["labels"].add(label)
    return groups


def analyze(image, masks, elapsed=0):
    groups = group_masks(image, masks)
    overlay = np.asarray(image).copy()
    # Blend the 380 g area allocation with a typical serving to dampen large masks.
    weights = {k: float(v["mask"].sum()) * FOODS[k]["density"] for k, v in groups.items()}
    denominator = sum(weights.values())
    output = []
    for key in sorted(groups, key=weights.get, reverse=True):
        group = groups[key]
        mask = group["mask"]
        color = tuple(bytes.fromhex(FOODS[key]["color"][1:]))
        overlay[mask] = overlay[mask] * 0.57 + np.array(color) * 0.43
        portion = FOODS[key]["portion"]
        grams = min(1.6 * portion, (380 * weights[key] / denominator + portion) / 2)
        output.append({
            "id": key, "labels": sorted(group["labels"]), "score": round(group["score"], 3),
            "area": round(float(mask.mean()), 4), "grams": round(grams),
        })
    jpeg = io.BytesIO()
    Image.fromarray(overlay).save(jpeg, "JPEG", quality=89)
    return {"items": output, "ms": round(elapsed), "overlay": base64.b64encode(jpeg.getvalue()).decode("ascii")}


def estimate(items):
    return {
        field: sum(item["grams"] * FOODS[item["id"]][field] / 100 for item in items)
        for field in ("kcal", "protein", "fat", "carbs")
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Estimate a meal from a local photo.")
    parser.add_argument("image", type=Path)
    parser.add_argument("--overlay", type=Path)
    args = parser.parse_args()
    photo = open_image(args.image)
    result = analyze(photo, *detect(photo))
    overlay = result.pop("overlay")
    if args.overlay:
        args.overlay.write_bytes(base64.b64decode(overlay))
    result["nutrition"] = estimate(result["items"])
    print(json.dumps(result, indent=2))
