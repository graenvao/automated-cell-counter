import cv2
import numpy as np
import pandas as pd
from scipy import ndimage
from skimage.feature import peak_local_max
from skimage.measure import regionprops
from skimage.morphology import binary_opening, disk, remove_small_objects
from skimage.segmentation import watershed


def threshold_nuclei(image):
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
    return threshold, cleaned.astype("uint8") * 255


def segment_nuclei(mask):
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
    return watershed(-distance, markers, mask=foreground, connectivity=connectivity), marker_count


def select_nuclei(labels):
    regions = regionprops(labels)
    nuclei = [region for region in regions if 50 <= region.area <= 1500]
    return nuclei, len(regions) - len(nuclei)


def outline_nuclei(image, labels, nuclei):
    if labels.shape != image.shape[:2]:
        raise ValueError(f"Label shape {labels.shape} does not match image shape {image.shape[:2]}")

    # Scale the original TIFF intensities for an 8-bit display overlay.
    overlay = cv2.normalize(image, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
    if overlay.ndim == 2:
        overlay = cv2.cvtColor(overlay, cv2.COLOR_GRAY2BGR)
    elif overlay.shape[2] == 4:
        overlay = cv2.cvtColor(overlay, cv2.COLOR_BGRA2BGR)

    for region in nuclei:
        row, col = region.slice[0].start, region.slice[1].start
        contours, _ = cv2.findContours(
            region.image.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE,
            offset=(col, row),
        )
        cv2.drawContours(overlay, contours, -1, (0, 255, 0), thickness=1)
    return overlay


def nucleus_metrics(nuclei):
    columns = ["Cell_ID", "Area_Pixels", "Perimeter", "Centroid_Y", "Centroid_X"]
    rows = []
    for region in nuclei:
        centroid_y, centroid_x = region.centroid
        rows.append(
            (region.label, int(region.area), region.perimeter, centroid_y, centroid_x)
        )

    return pd.DataFrame(rows, columns=columns)
