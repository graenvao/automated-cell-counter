from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np

from nuclei_pipeline import outline_nuclei, select_nuclei


def main():
    project_root = Path(__file__).resolve().parents[1]
    labels = np.load(project_root / "output" / "labels.npy", allow_pickle=False)
    image_path = project_root / "data" / "sample_image.tif"
    image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Could not read TIFF: {image_path}")
    nuclei, rejected = select_nuclei(labels)
    try:
        overlay = outline_nuclei(image, labels, nuclei)
    except ValueError as error:
        raise SystemExit(str(error)) from error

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
    print(f"Artifacts filtered out: {rejected}")


if __name__ == "__main__":
    main()
