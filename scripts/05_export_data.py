from pathlib import Path

import numpy as np
import pandas as pd
from skimage.measure import regionprops


def main():
    output_dir = Path(__file__).resolve().parents[1] / "output"
    labels = np.load(output_dir / "labels.npy", allow_pickle=False)
    columns = ["Cell_ID", "Area_Pixels", "Perimeter", "Centroid_Y", "Centroid_X"]
    rows = []
    for region in regionprops(labels):
        if 50 <= region.area <= 1500:
            centroid_y, centroid_x = region.centroid
            rows.append(
                (region.label, int(region.area), region.perimeter, centroid_y, centroid_x)
            )

    metrics = pd.DataFrame(rows, columns=columns)
    csv_path = output_dir / "cell_metrics.csv"
    metrics.to_csv(csv_path, index=False)
    print(f"Exported {len(metrics)} cells to {csv_path}")


if __name__ == "__main__":
    main()
