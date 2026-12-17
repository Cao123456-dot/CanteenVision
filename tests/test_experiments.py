"""Regression checks for the two experiments reported in the paper."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

import nutrition5k as n5
from compare_views import check_selection

FIGURES = n5.ROOT / "report" / "figures"


class ExperimentTests(unittest.TestCase):
    def test_view_selection_uses_only_other_meals(self):
        report = json.loads((FIGURES / "views.json").read_text(encoding="utf-8"))
        rows = report["meals"]
        result = check_selection(rows)
        self.assertEqual(result, report["leave_one_out"])
        self.assertEqual([f["view"] for f in result["folds"]], ["rotate_180"] * 9)
        for i, row in enumerate(rows):
            altered = list(rows)
            altered[i] = dict(row, reference=[])
            self.assertEqual(check_selection(altered)["folds"][i]["selection_f1"],
                             result["folds"][i]["selection_f1"])

    def test_published_parameters_and_tables(self):
        groups = n5.load_features(n5.FEATURES)
        self.assertEqual([len(groups[s]) for s in ("train", "test")], [256, 128])
        published = json.loads(n5.PARAMS.read_text(encoding="utf-8"))
        refit = n5.train(groups["train"])
        self.assertEqual(refit["categories"], published["categories"])
        self.assertEqual(refit["constant"], published["constant"])
        for variant in ("area", "group_areas"):
            for key, value in refit[variant].items():
                np.testing.assert_allclose(value, published[variant][key], atol=1e-9)
        expected = json.loads((FIGURES / "energy.json").read_text(encoding="utf-8"))
        with TemporaryDirectory() as tmp:
            for params in (published, refit):
                self.assertEqual(n5.evaluate(groups, params, Path(tmp)), expected)
                for file in ("energy_by_mass.csv", "energy.csv"):
                    self.assertEqual((Path(tmp) / file).read_text(encoding="utf-8"),
                                     (FIGURES / file).read_text(encoding="utf-8"))

    def test_features_have_no_reference_mass_or_energy(self):
        groups = n5.load_features(n5.FEATURES)
        r = groups["test"][0]
        x, _ = n5.arrays([r, dict(r, kcal="99999", grams="123", app_kcal="765")])
        np.testing.assert_array_equal(x[0], x[1])
        self.assertEqual(x.shape[1], 15)
        self.assertTrue(all(float(a["oil"]) == 0 for a in groups["train"] + groups["test"]))

    def test_constant_columns_and_signed_errors(self):
        x = np.zeros((3, 2))
        y = np.array([10.0, 10.0, 40.0])
        p = n5.fit(x, y)
        np.testing.assert_allclose(n5.predict(x, p), [20, 20, 20])
        self.assertEqual(n5.errors(np.zeros(3), y), {"mae": 20, "bias": -20, "median_ae": 10})


if __name__ == "__main__":
    unittest.main()
