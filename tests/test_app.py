"""Streamlit user-flow regression tests using the actual app.py entry point."""
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def by_label(elements, label):
    return next(element for element in elements if element.label == label)


class AppFlowTest(unittest.TestCase):
    def test_reference_workflow(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()
        self.assertFalse(app.exception)
        self.assertEqual(by_label(app.metric, "Retained nuclei").value, "91")
        self.assertEqual(by_label(app.metric, "Watershed candidates").value, "93")
        self.assertEqual(len(app.get("download_button")), 2)
        for layer in ("Raw", "Threshold", "Labels", "QC", "Overlay"):
            by_label(app.radio, "Image layer").set_value(layer).run()
            self.assertFalse(app.exception)
        by_label(app.checkbox, "Exclude objects touching image border").check().run()
        self.assertFalse(app.exception)
        self.assertLess(int(by_label(app.metric, "Retained nuclei").value), 91)
        by_label(app.checkbox, "Known isotropic pixel size").check().run()
        self.assertIn("µm²", by_label(app.metric, "Median area").value)
        self.assertFalse(app.exception)
        by_label(app.number_input, "Minimum area (px²)").set_value(2000).run()
        self.assertTrue(app.error)
        self.assertFalse(app.exception)
        by_label(app.number_input, "Minimum area (px²)").set_value(50).run()
        self.assertFalse(app.error)
        self.assertFalse(app.exception)
        by_label(app.selectbox, "BBBC039 field").set_value("P19 / s6 · second field").run()
        self.assertFalse(app.exception)
        self.assertTrue(by_label(app.metric, "Retained nuclei").value.isnumeric())
        by_label(app.selectbox, "BBBC039 field").set_value("C23 / s2 · third field").run()
        self.assertFalse(app.exception)
        by_label(app.radio, "Image source").set_value("Upload an image").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.info)
        self.assertFalse(app.metric)


if __name__ == "__main__":
    unittest.main()
