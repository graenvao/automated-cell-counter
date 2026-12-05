from pathlib import Path

import cv2
import matplotlib
import numpy as np
from skimage.color import label2rgb

from nuclei_pipeline import segment_nuclei

matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    output_dir = Path(__file__).resolve().parents[1] / "output"
    mask_path = output_dir / "02_threshold.png"
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise SystemExit(f"Could not read threshold mask: {mask_path}")

    labels, marker_count = segment_nuclei(mask)

    np.save(output_dir / "labels.npy", labels)
    visualization = label2rgb(labels, bg_label=0, bg_color=(0, 0, 0))
    plt.imsave(output_dir / "03_watershed.png", visualization)
    print(f"Watershed regions: {marker_count}")


if __name__ == "__main__":
    main()

