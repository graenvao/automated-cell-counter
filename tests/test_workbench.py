import io
import json
from pathlib import Path
import unittest
import zipfile

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from scripts.workbench import (
    Settings, analyze, calibrated_metrics, decode_image, display_image, export_bundle,
    inspector_crop,
)
from scripts.nuclei_pipeline import select_nuclei

ROOT = Path(__file__).resolve().parents[1]


def png(image):
    success, data = cv2.imencode(".png", image)
    assert success
    return data.tobytes()


def synthetic(dark=False):
    image = np.zeros((180, 240), dtype=np.uint16)
    cv2.circle(image, (50, 45), 10, 45000, thickness=-1)
    cv2.circle(image, (145, 105), 14, 50000, thickness=-1)
    cv2.circle(image, (0, 145), 13, 50000, thickness=-1)
    return png(65535-image if dark else image)


class WorkbenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = analyze((ROOT / "data/sample_image.tif").read_bytes())
        cls.synthetic = analyze(synthetic())

    def test_reference_reproduces_legacy_outputs(self):
        legacy = pd.read_csv(ROOT / "output/cell_metrics.csv")
        actual = self.reference.retained[legacy.columns]
        self.assertEqual(self.reference.count, 91)
        self.assertEqual(len(self.reference.candidates), 93)
        np.testing.assert_array_equal(self.reference.labels, np.load(ROOT / "output/labels.npy"))
        np.testing.assert_allclose(actual.to_numpy(), legacy.to_numpy(), atol=1e-10)
        baseline_nuclei, discarded = select_nuclei(self.reference.labels)
        self.assertEqual(len(baseline_nuclei), self.reference.count)
        self.assertEqual(discarded, 2)

    def test_source_metadata_and_native_intensity(self):
        self.assertEqual(self.reference.image.dtype, np.uint16)
        self.assertEqual(self.reference.image.shape, (520, 696))
        self.assertEqual(self.synthetic.image.dtype, np.uint16)
        self.assertGreater(self.synthetic.candidates["Mean_Intensity"].min(), 255)

    def test_synthetic_nuclei_and_border_policy(self):
        self.assertEqual(self.synthetic.count, 3)
        rejected = analyze(synthetic(), Settings(exclude_border=True))
        self.assertEqual(rejected.count, 2)
        self.assertEqual((rejected.candidates["Status"] == "At border").sum(), 1)
        self.assertEqual(set(np.unique(rejected.retained_labels))- {0}, set(rejected.retained["Cell_ID"]))

    def test_area_filter_reason_and_id_preservation(self):
        restricted = analyze(synthetic(), Settings(min_area=450))
        self.assertGreater(int((restricted.candidates["Status"] == "Too small").sum()), 0)
        ids = set(np.unique(restricted.retained_labels)) - {0}
        self.assertEqual(ids, set(restricted.retained["Cell_ID"]))
        self.assertEqual(len(ids), restricted.count)

    def test_explicit_dark_polarity(self):
        dark = analyze(synthetic(dark=True), Settings(polarity="dark"))
        # Inverse intensity has the same foreground and geometry.
        np.testing.assert_array_equal(self.synthetic.labels, dark.labels)

    def test_calibration_preserves_pixel_units(self):
        table = calibrated_metrics(self.synthetic, 0.25)
        np.testing.assert_allclose(table.Area_um2, table.Area_Pixels * 0.0625)
        np.testing.assert_allclose(table.Perimeter_um, table.Perimeter * 0.25)
        self.assertNotIn("Area_um2", calibrated_metrics(self.synthetic).columns)
        for bad in (0, -1, np.inf, np.nan):
            with self.assertRaises(ValueError):
                calibrated_metrics(self.synthetic, bad)

    def test_visual_layers_and_crops(self):
        h, w = self.synthetic.labels.shape
        for layer in ["Overlay", "Raw", "Threshold", "Labels", "QC"]:
            picture = display_image(self.synthetic, layer)
            self.assertEqual(picture.shape, (h, w, 3))
            self.assertEqual(picture.dtype, np.uint8)
        selected = int(self.synthetic.candidates.iloc[0]["Cell_ID"])
        crop = inspector_crop(self.synthetic, selected)
        self.assertGreater(crop.shape[0], 0)
        self.assertTrue(np.any(np.all(crop == [255, 255, 255], axis=2)))
        with self.assertRaises(ValueError):
            inspector_crop(self.synthetic, 100000)

    def test_export_bundle_integrity(self):
        result = analyze(synthetic(), Settings(exclude_border=True))
        zipped = export_bundle(result, "synthetic.png", pixel_size_um=0.5)
        with zipfile.ZipFile(io.BytesIO(zipped)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"cell_metrics.csv", "all_candidates.csv",
                "qc_overlay.png", "threshold_mask.png", "retained_labels.npy", "manifest.json"})
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["source"]["sha256"], result.source_sha256)
            self.assertEqual(manifest["retained_count"], result.count)
            self.assertTrue(manifest["settings"]["exclude_border"])
            self.assertEqual(manifest["pixel_size_um"], 0.5)
            labels = np.load(io.BytesIO(archive.read("retained_labels.npy")), allow_pickle=False)
            np.testing.assert_array_equal(labels, result.retained_labels)
            table = pd.read_csv(io.BytesIO(archive.read("cell_metrics.csv")))
            self.assertEqual(set(table.Cell_ID), set(result.retained["Cell_ID"]))
            np.testing.assert_allclose(table.Area_um2, table.Area_Pixels * 0.25)
            for entry in ["qc_overlay.png", "threshold_mask.png"]:
                image = cv2.imdecode(np.frombuffer(archive.read(entry), np.uint8), cv2.IMREAD_UNCHANGED)
                self.assertEqual(image.shape[:2], result.labels.shape)

    def test_blank_input(self):
        result = analyze(png(np.zeros((50, 50), dtype=np.uint8)))
        self.assertEqual(result.count, 0)
        self.assertEqual(result.marker_count, 0)
        self.assertEqual(len(result.candidates), 0)
        self.assertEqual(display_image(result, "QC").shape, (50, 50, 3))
        self.assertTrue(export_bundle(result, "blank.png"))
        dark = analyze(png(np.full((30, 30), 14, dtype=np.uint8)), Settings(polarity="dark"))
        self.assertEqual(dark.count, 0)
        self.assertEqual(dark.marker_count, 0)

    def test_bad_or_stacked_images(self):
        for image in (b"", b"Not a microscope image", png(np.zeros((3, 3), np.uint8)),
                      png(np.zeros((2100, 2100), np.uint8))):
            with self.assertRaises(ValueError):
                decode_image(image)
        first = Image.new("L", (20, 20), 0)
        second = Image.new("L", (20, 20), 100)
        stream = io.BytesIO()
        first.save(stream, format="TIFF", save_all=True, append_images=[second])
        with self.assertRaisesRegex(ValueError, "stack"):
            decode_image(stream.getvalue())

    def test_color_and_alpha(self):
        image = cv2.imdecode(np.frombuffer(synthetic(), np.uint8), cv2.IMREAD_UNCHANGED)
        color = cv2.cvtColor(image, cv2.COLOR_GRAY2BGRA)
        result = analyze(png(color))
        np.testing.assert_array_equal(self.synthetic.labels, result.labels)
        self.assertEqual(result.count, 3)

    def test_invalid_settings(self):
        for kwargs in ({"min_area": 5, "max_area": 1}, {"min_distance": 0},
                       {"opening_radius": 11}, {"polarity": "unknown"}, {"min_speck_area": 0}):
            with self.assertRaises(ValueError):
                Settings(**kwargs)


if __name__ == "__main__":
    unittest.main()
