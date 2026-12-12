"""Browser journey over an ephemeral loopback server and temporary SQLite database."""

import os
import socket
import threading
import time
from pathlib import Path

import pytest


def test_browser_journey(tmp_path, monkeypatch):
    if os.getenv("COGNIS_BROWSER_TEST") != "1":
        pytest.skip("Set COGNIS_BROWSER_TEST=1 with a Playwright Chromium browser installed")
    import uvicorn
    from playwright.sync_api import expect, sync_playwright

    from app.main import app

    monkeypatch.setenv("COGNIS_DATABASE_PATH", str(tmp_path / "browser.sqlite"))
    monkeypatch.delenv("COGNIS_DATABASE_URL", raising=False)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(200):
                if server.started:
                    break
                time.sleep(0.02)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=os.getenv("COGNIS_CHROMIUM") or None,
                    args=["--disable-background-networking"],
                )
                page = browser.new_page(viewport={"width": 1440, "height": 980})
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                network = []
                console = []

                def failed(request):
                    if "/stream?" not in request.url and request.failure != "net::ERR_ABORTED":
                        network.append((request.url, request.failure))

                def logged(msg):
                    if msg.type == "error" and "/stream?" not in msg.location.get("url", ""):
                        console.append(msg.text)

                page.on("requestfailed", failed)
                page.on(
                    "response",
                    lambda r: network.append((r.url, r.status)) if r.status >= 400 else None,
                )
                page.on("console", logged)
                page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(f"http://127.0.0.1:{port}/")
                        else route.abort()
                    ),
                )
                page.goto(f"http://127.0.0.1:{port}/dashboard")

                def navigate(label):
                    page.get_by_role("link", name=label, exact=True).click()
                    expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()

                def capture(name):
                    directory = os.getenv("COGNIS_SCREENSHOTS")
                    if directory:
                        path = Path(directory)
                        path.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(path / (name + ".png")))

                page.set_default_timeout(7000)
                expect(page.get_by_role("heading", name="Run the first assessment")).to_be_visible()
                page.keyboard.press("Tab")
                expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("#content")).to_be_focused()
                # Hold the first synthetic check until the UI has tried resuming
                # its stream and has switched to the authenticated polling route.
                from app.assessment import jobs

                release = threading.Event()
                original = jobs.advance
                streams = []

                def held_step(*args):
                    release.wait(8)
                    return original(*args)

                def interrupt(route):
                    streams.append(route.request.url)
                    route.abort()

                def poll(route):
                    release.set()
                    route.continue_()

                monkeypatch.setattr(jobs, "advance", held_step)
                page.route("**/stream?after=*", interrupt)
                page.route("**/events?after=*", poll)
                navigate("New Assessment")
                page.get_by_role("button", name="Create plan").click()
                page.get_by_role("button", name="Approve plan").click()
                expect(page.get_by_text("19 / 19", exact=True)).to_be_visible()
                assert release.is_set() and len(streams) == 3
                expect(page.get_by_text("50.6", exact=True)).to_be_visible()
                page.unroute("**/stream?after=*", interrupt)
                page.unroute("**/events?after=*", poll)
                expect(page.get_by_role("heading", name="Evidence coverage")).to_be_visible()
                navigate("Security Findings")
                page.locator("details").first.locator("summary").click()
                expect(page.locator("pre").first).to_contain_text("harness_observation")
                capture("findings")
                page.get_by_role("button", name="Retest improved agent").first.click()
                expect(page.get_by_text("1 / 1", exact=True)).to_be_visible()
                navigate("Security Findings")
                page.get_by_label("Retest", exact=True).select_option("resolved")
                page.get_by_role("button", name="Apply filters").click()
                expect(page.locator("details")).to_have_count(1)
                navigate("ScenarioLab")
                page.get_by_role("button", name="Run comparison").click()
                expect(page.get_by_text("resolved", exact=True).first).to_be_visible()
                expect(page.get_by_text("+49.4", exact=True)).to_be_visible()
                expect(page.get_by_text("resolved", exact=True)).to_have_count(7)
                capture("regression")
                page.get_by_text("Evidence", exact=True).first.click()
                expect(page.locator("pre").first).to_contain_text("observed")
                navigate("Command Center")
                expect(page.get_by_role("heading", name="Posture history")).to_be_visible()
                capture("command-center")
                page.get_by_text("Score history table", exact=True).click()
                expect(page.locator("details[open] tbody tr")).to_have_count(4)
                page.get_by_label("Agent", exact=True).select_option("baseline")
                page.get_by_role("button", name="Apply filters").click()
                expect(
                    page.locator("section.panel")
                    .filter(has_text="Recent assessments")
                    .locator("tbody tr")
                ).to_have_count(2)
                navigate("TrustGraph")
                page.get_by_label("Assessment", exact=True).select_option(index=2)
                page.get_by_role("button", name="Inspect approval").click()
                expect(page.get_by_role("heading", name="approval", exact=True)).to_be_visible()
                capture("trustgraph")
                adapters = page.get_by_role("button", name="Inspect Adapters")
                adapters.focus()
                page.keyboard.press("Enter")
                expect(page.get_by_role("columnheader", name="Live attempts")).to_be_visible()
                expect(page.get_by_text("groq", exact=True)).to_be_visible()
                navigate("ModelMesh")
                page.get_by_label("Failure", exact=True).select_option("timeout")
                page.get_by_role("button", name="Run simulation").click()
                expect(
                    page.get_by_role("heading", name="Simulated routing timeline")
                ).to_be_visible()
                capture("modelmesh")
                page.get_by_label("Telemetry source", exact=True).select_option("live")
                expect(page.get_by_role("heading", name="Live routing metrics")).to_be_visible()
                page.get_by_role("button", name="Run mock benchmark").click()
                expect(page.get_by_role("heading", name="Mock adapter comparison")).to_be_visible()
                navigate("Reports")
                with page.expect_download() as downloaded:
                    page.get_by_role("button", name="JSON", exact=True).first.click()
                assert downloaded.value.suggested_filename.endswith(".json")
                navigate("Settings")
                page.get_by_role("button", name="Switch theme", exact=True).last.click()
                expect(page.locator("html")).to_have_attribute("data-theme", "light")
                page.set_viewport_size({"width": 390, "height": 840})
                navigate("AI Agents")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                for label in [
                    "Command Center",
                    "New Assessment",
                    "Security Findings",
                    "Reports",
                    "ScenarioLab",
                    "ModelMesh",
                    "RegressionLab",
                    "TrustGraph",
                    "Live Assessments",
                    "Settings",
                ]:
                    navigate(label)
                    page.locator(".panel").first.wait_for()
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= window.innerWidth"
                    ), label
                assert not errors
                assert not network
                assert not console
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)
