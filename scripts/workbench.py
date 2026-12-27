"""Auditable single-plane fluorescence nucleus measurement workflow."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
from importlib.metadata import version
import json
from zipfile import ZIP_DEFLATED, ZipFile

import cv2
import numpy as np
import pandas as pd
from PIL import Image, UnidentifiedImageError
from skimage.measure import regionprops

from scripts.nuclei_pipeline import segment_nuclei, threshold_nuclei

MAX_PIXELS = 4_000_000
MAX_BYTES = 20 * 1024 * 1024
VERSION = "workbench-1.0"
METRIC_COLUMNS = [
    "Cell_ID", "Area_Pixels", "Perimeter", "Centroid_Y", "Centroid_X",
    "Equivalent_Diameter_Pixels", "Eccentricity", "Mean_Intensity",
    "Touches_Border", "Status", "Y_Min", "X_Min", "Y_Max_Exclusive", "X_Max_Exclusive",
]


@dataclass(frozen=True)
class Settings:
    polarity: str = "auto"
    min_speck_area: int = 50
    opening_radius: int = 2
    min_distance: int = 15
    min_area: int = 50
    max_area: int = 1500
    exclude_border: bool = False

    def __post_init__(self):
        if self.polarity not in {"auto", "bright", "dark"}:
            raise ValueError("Choose auto, bright, or dark foreground.")
        if not 1 <= self.min_speck_area <= 10000 or not 0 <= self.opening_radius <= 10:
            raise ValueError("Speck area or opening radius is out of range.")
        if not 1 <= self.min_distance <= 100 or not 1 <= self.min_area <= self.max_area <= MAX_PIXELS:
            raise ValueError("Marker distance or area range is invalid.")


@dataclass
class Analysis:
    image: np.ndarray
    mask: np.ndarray
    labels: np.ndarray
    retained_labels: np.ndarray
    candidates: pd.DataFrame
    threshold: float
    marker_count: int
    settings: Settings
    source_sha256: str

    @property
    def retained(self):
        return self.candidates[self.candidates["Status"] == "Retained"].copy()

    @property
    def count(self):
        return len(self.retained)


def decode_image(raw: bytes) -> np.ndarray:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Image must be non-empty and no larger than 20 MiB.")
    try:
        # Inspect metadata before allocating the decoded image.
        with Image.open(BytesIO(raw)) as meta:
            if meta.format not in {"TIFF", "PNG", "JPEG"}:
                raise ValueError("Use a TIFF, PNG, or JPEG image.")
            if meta.width * meta.height > MAX_PIXELS:
                raise ValueError("Image exceeds four million pixels. Crop to a single field first.")
            if getattr(meta, "n_frames", 1) != 1:
                raise ValueError("Image stack detected. Export one microscopy plane before upload.")
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_UNCHANGED)
    except (cv2.error, OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("Could not decode a valid single-plane microscopy image.") from exc
    if image is None or image.dtype not in (np.dtype("uint8"), np.dtype("uint16")):
        raise ValueError("Upload an 8-bit or 16-bit integer microscopy image.")
    if image.ndim not in (2, 3) or (image.ndim == 3 and image.shape[2] not in (3, 4)):
        raise ValueError("Unsupported image channel configuration.")
    if min(image.shape[:2]) < 5 or image.shape[0] * image.shape[1] > MAX_PIXELS:
        raise ValueError("Image must be at least 5 × 5 and no larger than four million pixels.")
    return image


def grayscale(image):
    if image.ndim == 2:
        return image
    return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY if image.shape[2] == 4 else cv2.COLOR_BGR2GRAY)


def analyze(raw: bytes, settings: Settings = Settings()) -> Analysis:
    image = decode_image(raw)
    gray = grayscale(image)
    threshold, mask = threshold_nuclei(gray, polarity=settings.polarity,
                                      min_speck_area=settings.min_speck_area,
                                      opening_radius=settings.opening_radius)
    labels, marker_count = segment_nuclei(mask, min_distance=settings.min_distance)
    rows = []
    retained_ids = []
    h, w = labels.shape
    for region in regionprops(labels, intensity_image=gray):
        y0, x0, y1, x1 = region.bbox
        edge = y0 == 0 or x0 == 0 or y1 == h or x1 == w
        if region.area < settings.min_area:
            status = "Too small"
        elif region.area > settings.max_area:
            status = "Too large"
        elif settings.exclude_border and edge:
            status = "At border"
        else:
            status = "Retained"
            retained_ids.append(region.label)
        cy, cx = region.centroid
        rows.append([
            int(region.label), int(region.area), float(region.perimeter), float(cy), float(cx),
            float(region.equivalent_diameter_area), float(region.eccentricity),
            float(region.intensity_mean), bool(edge), status, y0, x0, y1, x1,
        ])
    table = pd.DataFrame(rows, columns=METRIC_COLUMNS)
    # Preserve the watershed IDs verbatim; zero is background or excluded.
    mapping = np.zeros(int(labels.max()) + 1, dtype=np.int32)
    if retained_ids:
        mapping[retained_ids] = retained_ids
    filtered = mapping[labels]
    return Analysis(image, mask, labels, filtered, table, threshold, marker_count, settings, sha256(raw).hexdigest())


def calibrated_metrics(analysis: Analysis, pixel_size_um: float | None = None):
    table = analysis.retained
    if pixel_size_um is not None:
        if not np.isfinite(pixel_size_um) or pixel_size_um <= 0:
            raise ValueError("Pixel size must be positive and finite.")
        table["Area_um2"] = table["Area_Pixels"] * pixel_size_um ** 2
        table["Perimeter_um"] = table["Perimeter"] * pixel_size_um
        table["Equivalent_Diameter_um"] = table["Equivalent_Diameter_Pixels"] * pixel_size_um
    return table


def display_image(analysis: Analysis, view="Overlay", selected_id=None):
    """Return RGB image, with retained contours in cyan and excluded ones in amber."""
    normalized = cv2.normalize(grayscale(analysis.image), None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
    base = cv2.cvtColor(normalized, cv2.COLOR_GRAY2RGB)
    if view == "Raw":
        return base
    if view == "Threshold":
        return np.repeat(analysis.mask[..., None], 3, axis=2)
    if view == "Labels":
        # Deterministic palette keyed by ID; no arbitrary segmentation class meaning.
        palette = np.array([[0, 0, 0]] + [
            [70 + (i * 53) % 186, 70 + (i * 97) % 186, 70 + (i * 149) % 186]
            for i in range(1, int(analysis.labels.max()) + 1)
        ], dtype=np.uint8)
        return palette[analysis.retained_labels]
    if view not in {"Overlay", "QC"}:
        raise ValueError("Unknown image view.")
    for row in analysis.candidates.itertuples(index=False):
        if row.Status != "Retained" and view != "QC" and row.Cell_ID != selected_id:
            continue
        y0, x0, y1, x1 = row.Y_Min, row.X_Min, row.Y_Max_Exclusive, row.X_Max_Exclusive
        local = (analysis.labels[y0:y1, x0:x1] == row.Cell_ID).astype(np.uint8)
        contours, _ = cv2.findContours(local, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE, offset=(x0, y0))
        color = (73, 224, 218) if row.Status == "Retained" else (255, 177, 64)
        if selected_id == row.Cell_ID:
            color = (255, 255, 255)
        cv2.drawContours(base, contours, -1, color, 2 if selected_id == row.Cell_ID else 1)
        if selected_id == row.Cell_ID:
            cv2.rectangle(base, (max(0, x0 - 3), max(0, y0 - 3)),
                          (min(base.shape[1]-1, x1+2), min(base.shape[0]-1, y1+2)), color, 1)
    return base


def inspector_crop(analysis: Analysis, cell_id: int, pad=12):
    rows = analysis.candidates[analysis.candidates["Cell_ID"] == cell_id]
    if len(rows) != 1:
        raise ValueError("Unknown watershed object ID.")
    row = rows.iloc[0]
    y0, x0 = max(0, row.Y_Min-pad), max(0, row.X_Min-pad)
    y1, x1 = min(analysis.labels.shape[0], row.Y_Max_Exclusive+pad), min(analysis.labels.shape[1], row.X_Max_Exclusive+pad)
    image = display_image(analysis, "QC", selected_id=cell_id)
    return image[int(y0):int(y1), int(x0):int(x1)]


def export_bundle(analysis: Analysis, source_name: str, pixel_size_um=None):
    metrics = calibrated_metrics(analysis, pixel_size_um)
    manifest = {
        "version": VERSION,
        "dependency_versions": {name: version(name) for name in (
            "numpy", "opencv-python-headless", "scikit-image", "scipy", "pandas", "Pillow")},
        "source": {"filename": source_name, "sha256": analysis.source_sha256,
                   "width": analysis.image.shape[1], "height": analysis.image.shape[0],
                   "dtype": str(analysis.image.dtype)},
        "settings": asdict(analysis.settings), "pixel_size_um": pixel_size_um,
        "otsu_threshold_8bit": analysis.threshold,
        "candidate_count": len(analysis.candidates), "retained_count": analysis.count,
        "notes": ["Measurements are algorithm estimates, not manual ground truth.",
                  "Pixel size must be user supplied; calibrated measurements assume square pixels.",
                  "Centroids use zero-based Y (row), X (column); bounds have exclusive maxima.",
                  "Perimeter is the regionprops pixel estimate, not a calibrated contour fit.",
                  "Mean intensity uses native grayscale values; color input is converted to grayscale.",
                  "Labels are int32, preserving candidate IDs; zero is background or excluded."],
    }
    label_bytes = BytesIO()
    np.save(label_bytes, analysis.retained_labels, allow_pickle=False)
    ok, png = cv2.imencode(".png", cv2.cvtColor(display_image(analysis, "QC"), cv2.COLOR_RGB2BGR))
    ok_mask, mask_png = cv2.imencode(".png", analysis.mask)
    if not (ok and ok_mask):
        raise ValueError("Could not encode export images.")
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as z:
        z.writestr("cell_metrics.csv", metrics.to_csv(index=False))
        z.writestr("all_candidates.csv", analysis.candidates.to_csv(index=False))
        z.writestr("qc_overlay.png", png.tobytes())
        z.writestr("threshold_mask.png", mask_png.tobytes())
        z.writestr("retained_labels.npy", label_bytes.getvalue())
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    return output.getvalue()
