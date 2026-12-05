from pathlib import Path

import cv2

from nuclei_pipeline import threshold_nuclei


def main():
    project_root = Path(__file__).resolve().parents[1]
    image_path = project_root / "data" / "sample_image.tif"
    image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Could not read TIFF: {image_path}")

    threshold, cleaned_mask = threshold_nuclei(image)

    output_path = project_root / "output" / "02_threshold.png"
    output_path.parent.mkdir(exist_ok=True)
    if not cv2.imwrite(str(output_path), cleaned_mask):
        raise SystemExit(f"Could not save PNG: {output_path}")

    print(f"Otsu threshold: {threshold:g}")
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()

