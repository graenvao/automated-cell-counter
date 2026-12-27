"""Optional Chromium QA. Start Streamlit locally, install Playwright separately,
then run: python tests/browser_smoke.py --url http://127.0.0.1:8501 --output qa
Use --chromium /path/to/chromium if no Playwright browser is installed.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright, expect


def wait_images(page):
    page.wait_for_function("""() => {
        const images = [...document.querySelectorAll('[data-testid=stImage] img')];
        return images.length >= 2 && images.every(i => i.complete && i.naturalWidth > 0);
    }""", timeout=45000)


def run(url, output, executable=None):
    output.mkdir(parents=True, exist_ok=True)
    synthetic = Image.new("L", (150, 150), 0)
    draw = ImageDraw.Draw(synthetic)
    draw.ellipse((20, 20, 46, 46), fill=220)
    draw.ellipse((85, 85, 112, 112), fill=220)
    synthetic.save(output / "synthetic.png")
    with sync_playwright() as pw:
        kwargs = {"executable_path": executable} if executable else {}
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--no-zygote"], **kwargs)
        ctx = browser.new_context(viewport={"width": 1440, "height": 1200}, accept_downloads=True)
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(url, wait_until="domcontentloaded")
        expect(page.get_by_test_id("stMetricValue").first).to_have_text("91", timeout=90000)
        expect(page.get_by_test_id("stException")).to_have_count(0)
        wait_images(page)
        page.screenshot(path=str(output / "desktop.png"), full_page=True)
        print("Desktop default:", page.get_by_test_id("stMetricValue").all_text_contents(), flush=True)
        page.get_by_text("QC", exact=True).click()
        expect(page.get_by_text("Cyan = retained; amber = rejected; white = selected object.")).to_be_visible(timeout=15000)
        wait_images(page)
        page.screenshot(path=str(output / "desktop-qc.png"), full_page=True)
        page.get_by_role("tab", name="Measurements").click()
        expect(page.get_by_text("Retained objects", exact=True)).to_be_visible(timeout=15000)
        page.wait_for_function("() => document.querySelectorAll('[data-testid=stVegaLiteChart] canvas, [data-testid=stVegaLiteChart] svg').length >= 2", timeout=20000)
        page.screenshot(path=str(output / "desktop-measurements.png"), full_page=True)
        page.get_by_role("tab", name="Export & methods").click()
        with page.expect_download(timeout=20000) as dl:
            page.get_by_role("button", name="Download complete analysis · ZIP").click()
        dl.value.save_as(output / "browser-download.zip")
        with ZipFile(output / "browser-download.zip") as zipfile:
            assert zipfile.testzip() is None
            assert json.loads(zipfile.read("manifest.json"))["retained_count"] == 91
        page.get_by_text("Upload an image", exact=True).click()
        page.locator("input[type=file]").set_input_files(str(output / "synthetic.png"))
        expect(page.get_by_test_id("stMetricValue").first).to_have_text("2", timeout=30000)
        page.get_by_role("tab", name="Inspect").click()
        wait_images(page)
        page.screenshot(path=str(output / "upload.png"), full_page=True)
        assert not errors, errors
        print("Desktop upload: 2 nuclei; browser ZIP: 91; page errors: none", flush=True)
        mobile = browser.new_context(viewport={"width": 390, "height": 844},
                                     is_mobile=True, has_touch=True, device_scale_factor=1)
        m = mobile.new_page()
        mobile_errors = []
        m.on("pageerror", lambda exc: mobile_errors.append(str(exc)))
        m.goto(url, wait_until="domcontentloaded")
        expect(m.get_by_test_id("stMetricValue").first).to_have_text("91", timeout=90000)
        wait_images(m)
        widths = m.evaluate("({w:window.innerWidth, scroll:document.documentElement.scrollWidth})")
        assert widths["scroll"] <= widths["w"] + 1, widths
        metric_rects = m.locator(".st-key-metrics_strip [data-testid=stMetric]").evaluate_all(
            "els => els.map(e => ({x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,w:e.getBoundingClientRect().width}))"
        )
        assert len(metric_rects) == 4, metric_rects
        assert abs(metric_rects[0]["y"] - metric_rects[1]["y"]) < 2, metric_rects
        m.screenshot(path=str(output / "mobile.png"), full_page=True)
        m.locator("[data-testid=stImage] img").first.scroll_into_view_if_needed()
        m.screenshot(path=str(output / "mobile-field.png"), full_page=True)
        assert not mobile_errors, mobile_errors
        print("Mobile viewport:", widths, "metric grid:", metric_rects, "page errors: none", flush=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    parser.add_argument("--output", type=Path, default=Path("qa"))
    parser.add_argument("--chromium")
    args = parser.parse_args()
    run(args.url, args.output.resolve(), args.chromium)
