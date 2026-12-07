**🌐 Language:** **English** | [中文](./README.zh-CN.md) | [Bahasa Indonesia](./README.id.md)

# Automated Cell Counter 🧬

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://automated-cell-counter-graenvao.streamlit.app/)

This project uses OpenCV and scikit-image to segment and count cell nuclei in fluorescence microscopy images. The pipeline processes one 16-bit TIFF and exports an outline overlay and per-nucleus measurements. The sample comes from the DNA channel of a U2OS cell imaging screen. [BBBC039 dataset](https://bbbc.broadinstitute.org/BBBC039)

---

## Project Layout

| Path | Contents |
| --- | --- |
| `scripts/` | Five numbered Python scripts, run in order |
| `requirements.txt` | Direct Python dependencies pinned to the tested versions |
| `data/` | Local input images, including `sample_image.tif` |
| `output/` | Generated images, segmentation labels, and measurements |

## Pipeline Steps

| Step | Script | Processing | Output in `output/` |
| --- | --- | --- | --- |
| 1. Explore | `01_explore.py` | Read the TIFF, print its shape and data type, and render the original image. | `01_original.png` |
| 2. Threshold | `02_threshold.py` | Normalize grayscale intensities to 8 bits, apply a 5 × 5 Gaussian blur and Otsu thresholding, remove objects smaller than 50 pixels, and apply binary opening. | `02_threshold.png` |
| 3. Watershed | `03_watershed.py` | Compute a foreground distance transform and use local maxima spaced at least 15 pixels apart within each connected component as watershed markers. | `03_watershed.png`, `labels.npy` |
| 4. Count | `04_count_and_overlay.py` | Count regions with areas from 50 to 1,500 pixels inclusive and trace their contours in green on the original image. | `04_final_count.png` |
| 5. Export | `05_export_data.py` | Apply the same area filter and export the label ID, area, perimeter, and centroid of each retained region. | `cell_metrics.csv` |

## How to Run

Use Python 3.11 and run these commands from the project root. Create and activate a virtual environment.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Place a BBBC039 TIFF at `data/sample_image.tif`. To reproduce the example, use `IXMtest_A02_s1_w1051DAA7C-7042-435F-99F0-1E847D9B42CB.tif` from the dataset's image archive. Then run the scripts in order.

```powershell
python scripts/01_explore.py
python scripts/02_threshold.py
python scripts/03_watershed.py
python scripts/04_count_and_overlay.py
python scripts/05_export_data.py
```

### Streamlit App

After installing the dependencies, start the local app from the project root.

```powershell
python -m streamlit run app.py
```

Upload a TIFF, PNG, or JPEG to see its nucleus count and contour overlay and download its measurements as a CSV.

## Results

The example image yielded **91 retained nuclei** after area filtering. The [final overlay](output/04_final_count.png) shows their green contours. The [cleaned mask](output/02_threshold.png) and [watershed visualization](output/03_watershed.png) show the intermediate segmentation results.

The [metrics CSV](output/cell_metrics.csv) contains one row per retained nucleus with the columns `Cell_ID`, `Area_Pixels`, `Perimeter`, `Centroid_Y`, and `Centroid_X`. Area is in square pixels, perimeter is in pixels, and centroids use zero-based row (Y) and column (X) coordinates.
