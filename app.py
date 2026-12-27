"""Interactive, auditable single-plane microscopy measurement workbench."""
from pathlib import Path
from hashlib import sha256

import altair as alt
import cv2
import numpy as np
import streamlit as st

from scripts.workbench import (
    Settings, analyze, calibrated_metrics, display_image, export_bundle,
    inspector_crop,
)

ROOT = Path(__file__).resolve().parent
DATASET_URL = "https://bbbc.broadinstitute.org/BBBC039"
SAMPLES = {
    "A02 / s1 · original reference": "sample_image.tif",
    "P19 / s6 · second field": "IXMtest_P19_s6_w10EBAD15B-2822-48B9-B9C8-4DF5D80AB940.tif",
    "C23 / s2 · third field": "IXMtest_C23_s2_w10533E965-3DC3-4556-9C26-EA8DD4F8DE61.tif",
}
STYLE = """
<style>
.block-container { max-width: 1450px; padding-top: 2.5rem; padding-bottom: 3rem; }
.kicker {color: #49e0da; font: 600 .72rem/1.4 monospace; letter-spacing:.14em;
         padding-bottom:.45rem; border-bottom: 1px solid #39494d; }
[data-testid="stMetric"] { border-top: 1px solid #39494d; padding-top: 1rem; }
[data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
[data-testid="stImage"] img { object-fit: contain; image-rendering: auto; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { line-height: 1.45; }
@media(max-width: 640px){
 .block-container {padding-top: 4rem;}
 .block-container h1 {font-size: 1.85rem; line-height: 1.12; padding-top: .45rem;}
 .st-key-metrics_strip [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .65rem; }
 .st-key-metrics_strip [data-testid="stColumn"] {
   flex: 1 0 calc(50% - .35rem) !important; min-width: 0 !important; width: calc(50% - .35rem) !important;
 }
 .st-key-metrics_strip [data-testid="stMetricValue"] { font-size: 1.45rem; }
 .st-key-metrics_strip [data-testid="stMetric"] { padding-top: .55rem; }
}
</style>
"""


def session_analysis(raw, settings):
    # Unlike global cache_data, uploaded microscopy stays in the current session.
    key = (sha256(raw).hexdigest(), settings)
    old = st.session_state.get("workbench_analysis")
    if old is None or old[0] != key:
        st.session_state.pop("workbench_analysis", None)
        st.session_state.pop("workbench_export", None)
        old = (key, analyze(raw, settings))
        st.session_state.workbench_analysis = old
    return old[1]


def session_bundle(result, name, pixel_size_um):
    key = (result.source_sha256, result.settings, name, pixel_size_um)
    old = st.session_state.get("workbench_export")
    if old is None or old[0] != key:
        old = (key, export_bundle(result, name, pixel_size_um))
        st.session_state.workbench_export = old
    return old[1]


def read_source():
    st.sidebar.markdown("### 01 / Specimen")
    source = st.sidebar.radio("Image source", ["Reference field", "Upload an image"])
    if source == "Reference field":
        field = st.sidebar.selectbox("BBBC039 field", list(SAMPLES))
        path = ROOT / "data" / SAMPLES[field]
        if not path.is_file():
            st.error("The bundled reference image is missing. Upload your own single-plane image.")
            return None, None, False
        return path.read_bytes(), path.name, True
    upload = st.sidebar.file_uploader("Microscopy image", type=["tif", "tiff", "png", "jpg", "jpeg"])
    st.sidebar.caption("Single plane, max 4 MP / 20 MiB. Grayscale 8- or 16-bit recommended. Uploaded images are processed by this app server; do not upload identifiable or sensitive specimens to the public demo.")
    if upload is None:
        return None, None, False
    return upload.getvalue(), Path(upload.name).name, False


def read_settings():
    st.sidebar.markdown("### 02 / Segmentation")
    polarity = st.sidebar.selectbox("Foreground polarity", ["auto", "bright", "dark"],
                                    format_func=lambda x: {"auto": "Automatic (sparse foreground)", "bright": "Bright nuclei", "dark": "Dark nuclei"}[x])
    distance = st.sidebar.slider("Watershed marker distance (px)", 3, 60, 15)
    with st.sidebar.expander("Preprocessing", expanded=False):
        specks = st.number_input("Remove specks below (px²)", 1, 10000, 50, step=5)
        opening = st.slider("Morphology opening radius (px)", 0, 10, 2)
    st.sidebar.markdown("### 03 / Acceptance criteria")
    area_min = st.sidebar.number_input("Minimum area (px²)", min_value=1, max_value=100000, value=50, step=10)
    area_max = st.sidebar.number_input("Maximum area (px²)", min_value=1, max_value=100000, value=1500, step=100)
    exclude_edge = st.sidebar.checkbox("Exclude objects touching image border", value=False)
    st.sidebar.markdown("### 04 / Calibration")
    calibrated = st.sidebar.checkbox("Known isotropic pixel size", value=False)
    scale = st.sidebar.number_input("Micrometres per pixel", min_value=0.0001, max_value=1000.0,
                                   value=0.5, format="%.4f", step=0.01) if calibrated else None
    st.sidebar.caption("No guessed scale; physical units are reported only with your supplied pixel size.")
    settings = Settings(polarity, int(specks), int(opening), int(distance), int(area_min),
                        int(area_max), exclude_edge)
    return settings, scale


def show_inspector(result, scale, key):
    st.markdown("#### Object inspector")
    if result.candidates.empty:
        st.caption("No watershed objects to inspect.")
        return None
    by_id = result.candidates.set_index("Cell_ID")
    selection = st.selectbox("Watershed object", options=by_id.index.tolist(),
                             format_func=lambda i: f"#{int(i):03d} · {by_id.loc[i, 'Status']}",
                             key=f"object_{key}")
    row = by_id.loc[selection]
    st.image(inspector_crop(result, int(selection)), width=240, caption="White box: selected object")
    st.write(f"**{row['Status']}**")
    if scale is None:
        st.metric("Area", f"{row['Area_Pixels']:,.0f} px²")
    else:
        st.metric("Area", f"{row['Area_Pixels'] * scale * scale:,.2f} µm²")
    st.caption(f"Centroid X {row['Centroid_X']:.1f} · Y {row['Centroid_Y']:.1f} px")
    st.caption(f"Mean intensity {row['Mean_Intensity']:.2f} (native grayscale)")
    st.caption(f"Eccentricity {row['Eccentricity']:.3f} · " +
               ("Touches border" if row["Touches_Border"] else "Inside field"))
    return int(selection)


def show_measurements(result, scale):
    table = calibrated_metrics(result, scale)
    if table.empty:
        st.info("No objects pass your acceptance criteria. Inspect the threshold and QC view.")
    else:
        area_col, area_unit = ("Area_um2", "Area (µm²)") if scale is not None else ("Area_Pixels", "Area (px²)")
        left, right = st.columns(2)
        with left:
            histogram = alt.Chart(table).mark_bar(color="#49E0DA").encode(
                x=alt.X(f"{area_col}:Q", title=area_unit, bin=alt.Bin(maxbins=14)),
                y=alt.Y("count():Q", title="Retained nuclei"),
                tooltip=[alt.Tooltip("count():Q", title="Nuclei")],
            ).properties(height=220, title="Area distribution")
            st.altair_chart(histogram, use_container_width=True)
        with right:
            scatter = alt.Chart(table).mark_circle(size=48, color="#49E0DA", opacity=0.70).encode(
                x=alt.X(f"{area_col}:Q", title=area_unit),
                y=alt.Y("Mean_Intensity:Q", title="Mean grayscale intensity"),
                tooltip=["Cell_ID", area_col, "Mean_Intensity", "Eccentricity"],
            ).properties(height=220, title="Size versus intensity")
            st.altair_chart(scatter, use_container_width=True)
    st.markdown("#### Retained objects")
    st.dataframe(table, hide_index=True, width="stretch", height=300,
                 column_config={"Cell_ID": st.column_config.NumberColumn("ID", format="%d")})
    with st.expander("All watershed candidates and rejection reasons"):
        st.dataframe(result.candidates, hide_index=True, width="stretch")


def main():
    st.set_page_config(page_title="Nuclei Counter | Microscopy Workbench", page_icon="◉",
                       layout="wide", initial_sidebar_state="auto")
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown('<div class="kicker">CELL COUNTER / FLUORESCENCE MICROSCOPY</div>', unsafe_allow_html=True)
    st.title("Nucleus measurement workbench")
    st.caption("An inspectable classical computer-vision pipeline for counting and measuring nuclei in individual microscopy fields.")
    raw, name, reference = read_source()
    try:
        settings, scale = read_settings()
    except ValueError as exc:
        st.error(str(exc))
        return
    if raw is None:
        st.session_state.pop("workbench_analysis", None)
        st.session_state.pop("workbench_export", None)
        st.info("Choose a bundled BBBC039 reference field or upload an image in the sidebar to start.")
        return
    with st.spinner("Running threshold, watershed and quality checks…"):
        try:
            result = session_analysis(raw, settings)
        except (ValueError, RuntimeError, cv2.error) as exc:
            st.error(str(exc))
            return

    h, w = result.labels.shape
    st.text(f"{name}  |  {w} × {h} px  |  {result.image.dtype}")
    if reference:
        st.caption("Source: [BBBC039 U2OS DNA-channel microscopy](" + DATASET_URL + "). These counts are computed, not hand-annotated ground truth.")
    elif result.image.ndim == 3:
        st.warning("Color image converted to grayscale for segmentation. Use one fluorescence channel for interpretable intensities.")

    retained = calibrated_metrics(result, scale)
    with st.container(key="metrics_strip"):
        cards = st.columns(4)
        cards[0].metric("Retained nuclei", f"{result.count:,}")
        cards[1].metric("Watershed candidates", f"{len(result.candidates):,}")
        median = retained["Area_um2" if scale is not None else "Area_Pixels"].median() if result.count else None
        cards[2].metric("Median area", f"{median:,.1f} " + ("µm²" if scale is not None else "px²") if median is not None else "—")
        cards[3].metric("Foreground coverage", f"{np.count_nonzero(result.mask) / result.mask.size:.1%}")

    if result.count == 0:
        st.warning("No retained nuclei. Check the raw and threshold views, then adjust polarity or area limits.")

    inspect_tab, measure_tab, export_tab = st.tabs(["Inspect", "Measurements", "Export & methods"])
    with inspect_tab:
        viewer, inspector = st.columns([2.6, 1])
        with inspector:
            key = f"{result.source_sha256[:12]}_{hash(settings)}"
            selected = show_inspector(result, scale, key)
        with viewer:
            view = st.radio("Image layer", ["Overlay", "Raw", "Threshold", "Labels", "QC"],
                            horizontal=True, label_visibility="visible")
            st.image(display_image(result, view, selected_id=selected), width="stretch")
            legends = {
                "Overlay": "Cyan = retained; white box = selected watershed object.",
                "Raw": "Native grayscale shown with display-only min–max contrast.",
                "Threshold": "White pixels = preprocessed foreground; black = background.",
                "Labels": "Distinct colors identify retained watershed object IDs. Colors carry no biological meaning.",
                "QC": "Cyan = retained; amber = rejected; white = selected object.",
            }
            st.caption(legends[view])
            st.markdown("#### Quality-control breakdown")
            qc = result.candidates["Status"].value_counts()
            qc_columns = st.columns(3)
            for column, label in zip(qc_columns, ["Too small", "Too large", "At border"]):
                column.metric(label, int(qc.get(label, 0)))
            edge_count = int(result.candidates["Touches_Border"].sum())
            st.caption(f"{edge_count} candidates touch the field boundary. Rejection counts are mutually exclusive: area limits assessed before border policy.")
    with measure_tab:
        show_measurements(result, scale)

    with export_tab:
        st.markdown("#### Reproducible results")
        cols = st.columns(2)
        cols[0].download_button("Download retained metrics · CSV", data=retained.to_csv(index=False),
                                file_name="cell_metrics.csv", mime="text/csv", on_click="ignore",
                                width="stretch")
        cols[1].download_button("Download complete analysis · ZIP",
                                data=session_bundle(result, name, scale),
                                file_name="nucleus_analysis.zip", mime="application/zip",
                                on_click="ignore", width="stretch", type="primary")
        st.caption("ZIP: retained CSV, all-candidates CSV, QC overlay PNG, threshold PNG, int32 retained-label array, and JSON manifest with input SHA-256, parameters and calibration.")
        st.markdown("#### Method")
        st.write("Min–max grayscale normalization → 5 × 5 Gaussian blur → Otsu threshold → speck removal and morphological opening → Euclidean distance watershed → area and optional border filtering.")
        st.write(f"Otsu threshold (8-bit normalized): **{result.threshold:.0f}**. Watershed markers: **{result.marker_count:,}**.")
        st.markdown("#### Measurement boundaries")
        st.write("This is an exploratory, single-plane segmentation workflow. It does not identify cell type or viability, interpret clinical specimens, or guarantee accurate counts across imaging conditions. Crowded cells may merge or split; threshold selection responds to contrast and foreground occupancy. Review the QC layer and object inspector before using measurements.")
        st.write("Area/perimeter are region-based pixel measurements. Physical units assume square pixels and use only the explicitly supplied scale. Intensity is the mean of original grayscale values, not a calibrated fluorescence measurement.")
        st.caption("The original project README reports 91 retained objects for the default reference field. This is a reproducibility check, not segmentation accuracy.")
        st.markdown("[Dataset provenance: Broad Bioimage Benchmark Collection · BBBC039](" + DATASET_URL + ")")
        st.markdown("[Source code and pipeline scripts](https://github.com/graenvao/automated-cell-counter)")


if __name__ == "__main__":
    main()
