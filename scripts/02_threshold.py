from pathlib import Path

import cv2
from skimage.morphology import binary_opening, disk, remove_small_objects


def main():
    project_root = Path(__file__).resolve().parents[1]
    image_path = project_root / "data" / "sample_image.tif"
    image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Could not read TIFF: {image_path}")

    grayscale = image
    if image.ndim == 3:
        grayscale = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    normalized = cv2.normalize(grayscale, None, 0, 255, cv2.NORM_MINMAX, dtype=cv2.CV_8U)
    blurred = cv2.GaussianBlur(normalized, (5, 5), sigmaX=0)
    threshold, mask = cv2.threshold(
        blurred, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU
    )

    # In this sparse field the background occupies most pixels.
    if cv2.countNonZero(mask) > mask.size / 2:
        mask = cv2.bitwise_not(mask)

    foreground = remove_small_objects(mask > 0, min_size=50)
    cleaned = binary_opening(foreground, footprint=disk(2))
    cleaned_mask = cleaned.astype("uint8") * 255

    output_path = project_root / "output" / "02_threshold.png"
    output_path.parent.mkdir(exist_ok=True)
    if not cv2.imwrite(str(output_path), cleaned_mask):
        raise SystemExit(f"Could not save PNG: {output_path}")

    print(f"Otsu threshold: {threshold:g}")
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()

