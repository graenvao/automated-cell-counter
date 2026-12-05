from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np
from skimage.measure import regionprops


def main():
    project_root = Path(__file__).resolve().parents[1]
    labels = np.load(project_root / "output" / "labels.npy", allow_pickle=False)
    image_path = project_root / "data" / "sample_image.tif"
    image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Could not read TIFF: {image_path}")
    if labels.shape != image.shape[:2]:
        raise SystemExit(f"Label shape {labels.shape} does not match image shape {image.shape[:2]}")

    # Scale the original TIFF intensities for an 8-bit display overlay.
    overlay = cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
    if overlay.ndim == 2:
        overlay = cv2.cvtColor(overlay, cv2.COLOR_GRAY2BGR)
    elif overlay.shape[2] == 4:
        overlay = cv2.cvtColor(overlay, cv2.COLOR_BGRA2BGR)

    regions = regionprops(labels)
    nuclei = [region for region in regions if 50 <= region.area <= 1500]
    for region in nuclei:
        row, col = region.slice[0].start, region.slice[1].start
        contours, _ = cv2.findContours(
            region.image.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE,
            offset=(col, row),
        )
        cv2.drawContours(overlay, contours, -1, (0, 255, 0), thickness=1)

    output_path = project_root / "output" / "04_final_count.png"
    encoded, png = cv2.imencode(".png", overlay)
    if not encoded:
        raise SystemExit(f"Could not save PNG: {output_path}")
    with NamedTemporaryFile(dir=output_path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        temp_path.write_bytes(png.tobytes())
        temp_path.replace(output_path)
    finally:
        temp_path.unlink(missing_ok=True)
    print(f"Total cells: {len(nuclei)}")
    print(f"Artifacts filtered out: {len(regions) - len(nuclei)}")


if __name__ == "__main__":
    main()


