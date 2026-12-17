"""Run from the project root with python -m unittest discover -s tests -v."""
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from pillow_heif import register_heif_opener

from app import app
from evaluate import energy_errors, metrics
from setup_model import SHA256, sha256
from vision import MODEL, ROOT, analyze, coarse, estimate, group_masks, open_image

IMAGES = ROOT / "data" / "images"


class Calculations(unittest.TestCase):
    def test_serving_math(self):
        self.assertEqual(estimate([{"id": "rice", "grams": 100}])["kcal"], 130)
        self.assertAlmostEqual(estimate([{"id": "egg", "grams": 50},
                                         {"id": "oil", "grams": 5}])["kcal"], 142.2)

    def test_exclusive_masks_and_area(self):
        photo = Image.new("RGB", (30, 30))
        a = np.zeros((30, 30), dtype=bool)
        b = a.copy()
        a[:, :20] = True
        b[:, 10:] = True
        tiny = np.zeros_like(a)
        tiny[0, 0] = True
        masks = [("rice", "rice", .9, a), ("egg", "egg", .7, b),
                 ("tofu", "tofu", .6, a)]
        groups = group_masks(photo, masks, 0)
        self.assertEqual(set(groups), {"rice", "egg"})
        self.assertEqual(groups["rice"]["mask"].sum(), 600)
        self.assertEqual(groups["egg"]["mask"].sum(), 300)
        self.assertFalse((groups["rice"]["mask"] & groups["egg"]["mask"]).any())
        self.assertEqual(group_masks(photo, [("egg", "egg", .99, tiny)]), {})

    def test_empty_and_cap(self):
        photo = Image.new("RGB", (18, 18))
        self.assertEqual(analyze(photo, [])["items"], [])
        mask = np.ones((18, 18), dtype=bool)
        self.assertEqual(analyze(photo, [("egg", "egg", .9, mask)])["items"][0]["grams"], 80)

    def test_coarse_scoring(self):
        self.assertEqual(coarse(["seafood", "poultry", "fruit"]), {"protein"})
        sample = [{"reference": ["rice", "egg"], "rule": ["rice", "tofu"]}]
        got = metrics(sample, "rule")
        self.assertEqual((got["tp"], got["fp"], got["fn"], got["f1"]), (1, 1, 1, .5))

    def test_measured_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "truth.csv"
            rows = [{"photo": "011", "kcal_estimate": 450}]
            path.write_text("image,measured_kcal\n011.webp,\n")
            self.assertEqual(energy_errors(rows, path), {"measured_meals": 0})
            path.write_text("image,measured_kcal\n011.webp,500\n")
            self.assertEqual(energy_errors(rows, path)["mape_percent"], 10.0)
            path.write_text("image,measured_kcal\n011.webp,0\n")
            with self.assertRaises(ValueError):
                energy_errors(rows, path)

    def test_decoding(self):
        register_heif_opener()
        for extension in ["JPEG", "WEBP", "HEIF", "PNG"]:
            photo = Image.new("RGB", (60, 30), "#4677cc")
            file = io.BytesIO()
            photo.save(file, extension)
            file.seek(0)
            self.assertEqual(open_image(file).size, (60, 30))

    def test_exif(self):
        photo = Image.new("RGB", (60, 30), "red")
        exif = photo.getexif()
        exif[274] = 6
        file = io.BytesIO()
        photo.save(file, "JPEG", exif=exif)
        self.assertEqual(open_image(file).size, (30, 60))


class Service(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_input_errors(self):
        for body in [{}, {"sample": "999"}, {"photo": (io.BytesIO(b"bad"), "photo.jpg")}]:
            self.assertEqual(self.client.post("/api/analyze", data=body).status_code, 400)
        oversized = {"photo": (io.BytesIO(bytes(20 * 1024 * 1024 + 1)), "meal.jpg")}
        self.assertEqual(self.client.post("/api/analyze", data=oversized).status_code, 413)
        self.assertEqual(self.client.get("/samples/999.webp").status_code, 404)

    def test_model_digest(self):
        self.assertEqual(sha256(MODEL), SHA256)

    @unittest.skipUnless((IMAGES / "014.webp").exists(), "Requires the class photo bundle")
    def test_same_pixels_same_prediction(self):
        a = self.client.post("/api/analyze", data={"sample": "014"}).get_json()
        b = self.client.post("/api/analyze", data={"photo": (
            io.BytesIO((IMAGES / "014.webp").read_bytes()), "renamed.jpg")}).get_json()
        self.assertEqual(a["items"], b["items"])
        self.assertEqual(round(a["nutrition"]["kcal"]), 464)
        self.assertIn("egg", {it["id"] for it in b["suggestions"]})
        self.assertNotIn("egg", {it["id"] for it in b["items"]})

    @unittest.skipUnless((IMAGES / "011.webp").exists(), "Requires the class photo bundle")
    def test_all_meals(self):
        reference = json.loads((ROOT / "report/figures/metrics.json").read_text())
        rows = []
        for case in reference["results"]:
            res = self.client.post("/api/analyze", data={"sample": case["photo"]})
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            groups = coarse(it["id"] for it in data["items"])
            more = coarse(it["id"] for it in data["suggestions"])
            self.assertFalse(groups & more)
            self.assertEqual(sorted(groups), case["filtered"])
            self.assertEqual(sorted(groups | more), case["review"])
            self.assertEqual(round(data["nutrition"]["kcal"]), case["kcal_estimate"])
            rows.append({"reference": case["reference"], "review": groups | more})
        self.assertAlmostEqual(metrics(rows, "review")["f1"], 58/69)


if __name__ == "__main__":
    unittest.main()
