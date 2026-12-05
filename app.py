import cv2
import numpy as np
import streamlit as st

from scripts.nuclei_pipeline import (
    nucleus_metrics,
    outline_nuclei,
    segment_nuclei,
    select_nuclei,
    threshold_nuclei,
)


def main():
    st.set_page_config(page_title="Cell Nuclei Counter")
    st.title("Cell Nuclei Counter")
    st.write("Upload a fluorescence microscopy image to segment and count its nuclei.")
    upload = st.file_uploader("Microscopy image", type=["tif", "tiff", "png", "jpg", "jpeg"])
    if upload is None:
        return

    try:
        image = cv2.imdecode(np.frombuffer(upload.getvalue(), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    except cv2.error:
        image = None
    if image is None:
        st.error("The image could not be read. Upload a valid TIFF, PNG, or JPEG.")
        return

    with st.spinner("Segmenting nuclei…"):
        try:
            _, mask = threshold_nuclei(image)
            labels, _ = segment_nuclei(mask)
            nuclei, _ = select_nuclei(labels)
            overlay = outline_nuclei(image, labels, nuclei)
            metrics = nucleus_metrics(nuclei)
        except cv2.error:
            st.error("This image could not be processed. Try an 8-bit or 16-bit grayscale image.")
            return

    st.metric("Total nuclei", len(nuclei))
    st.image(overlay, channels="BGR", caption="Green outlines show counted nuclei.", width="stretch")
    st.download_button(
        "Download cell metrics",
        data=metrics.to_csv(index=False),
        file_name="cell_metrics.csv",
        mime="text/csv",
        on_click="ignore",
    )


if __name__ == "__main__":
    main()
