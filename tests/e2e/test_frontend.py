"""Playwright functional tests of the real UI against a real backend with an isolated DB."""
import json
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e

PAGES = [("Research Overview", "Research Overview"), ("Dataset Explorer", "Dataset Explorer"), ("Sensor Data Explorer", "Sensor Data Explorer"),
         ("Bayesian Laboratory", "Bayesian Laboratory"), ("Experiment Manager", "Experiment Manager"), ("Model Registry", "Model Registry"),
         ("Evaluation Centre", "Evaluation Centre"), ("Technical Documentation", "Technical Documentation"), ("System Settings", "System Settings")]


def test_every_page_loads_via_navigation(server, page: Page):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(server)
    for link, heading in PAGES:
        page.get_by_role("link", name=link).click()
        expect(page.get_by_role("heading", name=heading, level=1)).to_be_visible()
    assert errors == []


def test_overview_reports_unexecuted_research_questions(server, page: Page):
    page.goto(server)
    expect(page.get_by_text("not executed").first).to_be_visible()
    expect(page.get_by_text("Imported results")).to_be_visible()


def test_bayes_lab_missing_observation_controls(server, page: Page):
    page.goto(server + "/bayes")
    expect(page.get_by_text("SYNTHETIC DEMONSTRATION")).to_be_visible()
    res = page.get_by_test_id("fusion-result")
    expect(res).to_be_visible()
    before = res.inner_text()
    page.get_by_label("optical available").uncheck()
    expect(page.get_by_text("unavailable", exact=True)).to_be_visible()
    page.wait_for_function("(b) => document.querySelector('[data-testid=fusion-result]').innerText !== b", arg=before)
    assert "10.200" in res.inner_text()  # thermal-only preset: mean 10.2, variance 0.8
    page.get_by_label("thermal available").uncheck()
    expect(page.get_by_text("No observations available")).to_be_visible()
    expect(page.get_by_test_id("fusion-result")).to_have_count(0)
    page.get_by_label("thermal available").check()
    page.get_by_role("button", name="Run simulation").click()
    expect(page.get_by_test_id("sim-result")).to_be_visible()


def test_bayes_lab_preset_changes_estimate(server, page: Page):
    page.goto(server + "/bayes")
    page.get_by_role("button", name="Clear day: both informative").click()
    res = page.get_by_test_id("fusion-result")
    page.wait_for_function("() => document.querySelector('[data-testid=fusion-result]')?.innerText.includes('0.600')")  # 1/(1/1.5+1/1.0)
    assert "9.9" in res.inner_text()


def test_dataset_explorer_browse_filter_viewer_and_integrity(server, page: Page):
    page.goto(server + "/dataset")
    page.get_by_role("tab", name="thermal_val").click()
    expect(page.get_by_text("1,144").first).to_be_visible()
    page.get_by_role("tab", name="browse").click()
    expect(page.get_by_text("1,144 images")).to_be_visible()
    page.get_by_label("Search images").fill("zzzz-no-such")
    expect(page.get_by_text("No images match these filters")).to_be_visible()
    page.get_by_label("Search images").fill("")
    page.locator("button[aria-label^='Open image']").first.click()
    expect(page.get_by_role("dialog", name="Image viewer")).to_be_visible()
    expect(page.get_by_text(re.compile(r"Annotations \(\d+\)"))).to_be_visible()
    page.get_by_role("button", name="Close").click()
    page.get_by_role("tab", name="integrity").click()
    expect(page.get_by_text("files_on_disk_not_in_coco").first).to_be_visible()
    page.get_by_role("tab", name="pairing").click()
    expect(page.get_by_text("share NO video ids")).to_be_visible()


def test_sensor_explorer_stats_and_degradation(server, page: Page):
    page.goto(server + "/sensors")
    expect(page.get_by_alt_text(re.compile("frame"))).to_be_visible()
    expect(page.get_by_text("RMS contrast")).to_be_visible()
    page.get_by_label("Raw 16-bit").check()
    expect(page.get_by_text("uint16")).to_be_visible()
    page.get_by_role("tab", name="Frame-matched test videos").click()
    expect(page.get_by_text("alignment is not verified")).to_be_visible()


def test_registry_import_validation_and_lifecycle(server, page: Page):
    page.goto(server + "/models")
    expect(page.get_by_text("No models registered")).to_be_visible()
    box = page.get_by_label("Artifact JSON")
    box.fill("{not json")
    page.get_by_role("button", name="Validate and import").click()
    expect(page.get_by_role("alert")).to_contain_text("Not valid JSON")
    box.fill(json.dumps({"title": "x", "model_name": "m", "model_version": "1", "dataset": "d", "dataset_split": "s", "task": "t", "metrics": {"nll": 1.0}}))
    page.get_by_role("button", name="Validate and import").click()
    expect(page.get_by_role("alert")).to_contain_text("Request validation failed")
    box.fill(json.dumps({"title": "E2E imported", "model_name": "e2e-model", "model_version": "9", "dataset": "d", "dataset_split": "s", "task": "t",
                         "source": "e2e fixture (not a real result)", "metrics": {"nll": 1.25, "ece": 0.05}}))
    page.get_by_role("button", name="Validate and import").click()
    expect(page.get_by_text("UNVERIFIED")).to_be_visible()
    expect(page.get_by_text("e2e-model")).to_be_visible()
    page.get_by_role("link", name="Evaluation Centre").click()
    page.get_by_role("tab", name="Imported artifacts").click()
    page.get_by_text("E2E imported").click()
    expect(page.get_by_text("not reproduced by AERIS").first).to_be_visible()
    page.get_by_role("button", name="Delete").click()
    expect(page.get_by_text("No imported artifacts")).to_be_visible()


def test_experiment_manager_empty_state_and_form(server, page: Page):
    page.goto(server + "/experiments")
    expect(page.get_by_text("No experiments yet")).to_be_visible()
    expect(page.get_by_role("button", name=re.compile("Compare selected"))).to_be_disabled()
    page.get_by_label("Experiment name").fill("")
    page.get_by_role("button", name="Launch experiment").click()
    expect(page.get_by_text("No experiments yet")).to_be_visible()  # required field blocked the submit


def test_evaluation_centre_empty_state_is_honest(server, page: Page):
    page.goto(server + "/evaluation")
    expect(page.get_by_text("No completed experiments yet")).to_be_visible()
    page.get_by_role("tab", name="Fusion (exploratory)").click()
    expect(page.get_by_text("No completed experiment")).to_be_visible()


def test_settings_rejects_bad_directory_and_shows_environment(server, page: Page):
    page.goto(server + "/settings")
    expect(page.get_by_text("PyTorch")).to_be_visible()
    page.get_by_label("Data directory").fill("/definitely/not/here")
    page.get_by_role("button", name="Save settings").click()
    expect(page.get_by_role("alert")).to_contain_text("Directory does not exist")


def test_documentation_renders_markdown(server, page: Page):
    page.goto(server + "/docs")
    expect(page.get_by_test_id("doc-body")).to_be_visible()
    page.get_by_role("button", name="Original methodology").click()
    expect(page.get_by_test_id("doc-body")).to_contain_text("Bayesian Sensor Fusion")


def test_mobile_layout_has_collapsible_nav(server, page: Page):
    page.set_viewport_size({"width": 390, "height": 800})
    page.goto(server)
    page.get_by_role("button", name="Toggle navigation").click()
    page.get_by_role("link", name="Bayesian Laboratory").click()
    expect(page.get_by_role("heading", name="Bayesian Laboratory", level=1)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
