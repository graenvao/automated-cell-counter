from pathlib import Path

import numpy as np

from nuclei_pipeline import nucleus_metrics, select_nuclei


def main():
    output_dir = Path(__file__).resolve().parents[1] / "output"
    labels = np.load(output_dir / "labels.npy", allow_pickle=False)
    nuclei, _ = select_nuclei(labels)
    metrics = nucleus_metrics(nuclei)
    csv_path = output_dir / "cell_metrics.csv"
    metrics.to_csv(csv_path, index=False)
    print(f"Exported {len(metrics)} cells to {csv_path}")


if __name__ == "__main__":
    main()
