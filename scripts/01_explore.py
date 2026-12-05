from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    project_root = Path(__file__).resolve().parents[1]
    image_path = project_root / "data" / "sample_image.tif"
    image = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise SystemExit(f"Could not read TIFF: {image_path}")

    print(f"Shape: {image.shape}")
    print(f"Dtype: {image.dtype}")

    display_image = image
    if image.ndim == 3:
        conversion = cv2.COLOR_BGRA2RGBA if image.shape[2] == 4 else cv2.COLOR_BGR2RGB
        display_image = cv2.cvtColor(image, conversion)
        if display_image.dtype.kind == "u" and display_image.dtype.itemsize > 1:
            display_image = display_image / (2 ** (8 * display_image.dtype.itemsize) - 1)

    output_path = project_root / "output" / "01_original.png"
    output_path.parent.mkdir(exist_ok=True)
    figure, axes = plt.subplots(figsize=(8, 8), layout="constrained")
    axes.imshow(display_image, cmap="gray")
    axes.set_axis_off()
    figure.savefig(output_path, dpi=150)
    plt.close(figure)


if __name__ == "__main__":
    main()
