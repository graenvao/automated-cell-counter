from pathlib import Path

import cv2
import matplotlib
import numpy as np
from scipy import ndimage
from skimage.color import label2rgb
from skimage.feature import peak_local_max
from skimage.segmentation import watershed

matplotlib.use("Agg")
from matplotlib import pyplot as plt


def main():
    output_dir = Path(__file__).resolve().parents[1] / "output"
    mask_path = output_dir / "02_threshold.png"
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise SystemExit(f"Could not read threshold mask: {mask_path}")

    foreground = mask > 0
    # Include background beyond the image edge for cells that touch the border.
    padded = np.pad(foreground, 1, constant_values=False)
    distance = ndimage.distance_transform_edt(padded)[1:-1, 1:-1]
    connectivity = ndimage.generate_binary_structure(2, 1)
    components, component_count = ndimage.label(foreground, structure=connectivity)
    peaks = peak_local_max(
        distance, labels=components, min_distance=15, exclude_border=False,
        p_norm=2,
    )
    markers = np.zeros(mask.shape, dtype=np.int32)
    marker_count = len(peaks)
    markers[tuple(peaks.T)] = np.arange(1, marker_count + 1)

    # Give isolated flat components a marker so the area filter sees them too.
    missing = np.setdiff1d(np.arange(1, component_count + 1), components[tuple(peaks.T)])
    if missing.size:
        positions = ndimage.maximum_position(distance, labels=components, index=missing)
        for marker_count, position in enumerate(positions, start=marker_count + 1):
            markers[position] = marker_count
    labels = watershed(-distance, markers, mask=foreground, connectivity=connectivity)

    np.save(output_dir / "labels.npy", labels)
    visualization = label2rgb(labels, bg_label=0, bg_color=(0, 0, 0))
    plt.imsave(output_dir / "03_watershed.png", visualization)
    print(f"Watershed regions: {marker_count}")


if __name__ == "__main__":
    main()

