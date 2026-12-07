"""Capture real screenshots of the running app (default http://127.0.0.1:8000) into artifacts/screenshots."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parents[1] / "artifacts" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        def shot(name, path, action=None, wait=1500):
            pg.goto(BASE + path); pg.wait_for_timeout(wait)
            if action: action(); pg.wait_for_timeout(1500)
            pg.screenshot(path=str(OUT / f"{name}.png")); print("ok", name)
        shot("overview", "/")
        shot("dataset_stats", "/dataset", lambda: pg.get_by_role("tab", name="thermal_train").click())
        shot("dataset_browse", "/dataset", lambda: (pg.get_by_role("tab", name="browse").click(), pg.wait_for_timeout(2500)))
        def viewer():
            pg.get_by_role("tab", name="browse").click(); pg.wait_for_timeout(2000)
            pg.locator("button[aria-label^='Open image']").nth(2).click()
        shot("dataset_viewer", "/dataset", viewer, 1500)
        shot("dataset_integrity", "/dataset", lambda: pg.get_by_role("tab", name="integrity").click())
        shot("dataset_pairing", "/dataset", lambda: pg.get_by_role("tab", name="pairing").click())
        def sensors():
            pg.get_by_label("Raw 16-bit").check(); pg.get_by_label("Colormap").select_option("inferno"); pg.get_by_label("Annotation boxes").check(); pg.wait_for_timeout(2500)
        shot("sensors", "/sensors", sensors)
        def paired():
            pg.get_by_role("tab", name="Frame-matched test videos").click(); pg.wait_for_timeout(1500)
            pg.get_by_label("Degradation").select_option("fog"); pg.wait_for_timeout(2500)
        shot("sensors_paired_fog", "/sensors", paired)
        shot("bayes", "/bayes", lambda: pg.get_by_role("button", name="Run simulation").click())
        shot("bayes_none", "/bayes", lambda: (pg.get_by_role("button", name="All sensors failed").click()))
        shot("experiments", "/experiments", lambda: pg.locator("tbody tr").first.click())
        shot("registry", "/models")
        shot("evaluation_aggregate", "/evaluation", wait=2500)
        def det():
            pg.get_by_role("tab", name="Individual results").click(); pg.wait_for_timeout(1500)
            pg.get_by_label("Search results").fill("thermal · gaussian_nll · test"); pg.wait_for_timeout(1500)
            pg.locator("tbody tr").first.click()
        shot("evaluation_detail", "/evaluation", det)
        shot("evaluation_fusion", "/evaluation", lambda: pg.get_by_role("tab", name="Fusion (exploratory)").click(), 2500)
        shot("docs", "/docs")
        shot("settings", "/settings")
        pg2 = b.new_page(viewport={"width": 390, "height": 800}); pg2.goto(BASE + "/bayes"); pg2.wait_for_timeout(2000); pg2.screenshot(path=str(OUT / "mobile_bayes.png")); print("ok mobile")
        b.close()


main()
