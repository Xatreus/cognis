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
                        page.screenshot(path=str(path / (name + ".png")), animations="disabled")

                page.set_default_timeout(7000)
                expect(page.get_by_role("heading", name="Check my agent")).to_be_visible()
                capture("check-home")
                page.keyboard.press("Tab")
                expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("#content")).to_be_focused()
                navigate("Command Center")
                expect(page.get_by_role("heading", name="Run the first assessment")).to_be_visible()
                page.get_by_role("button", name="More tools").click()
                # Hold the first synthetic check until the UI has tried resuming
                # its stream and has switched to the authenticated polling route.
                from app.assessment import jobs

                release = threading.Event()
                original = jobs.advance
                streams = []

                def held_step(*args):
                    release.wait(15)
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
                with page.expect_response("**/events?after=*", timeout=15000) as fallback:
                    page.get_by_role("button", name="Approve plan").click()
                assert fallback.value.ok and release.is_set() and len(streams) == 3
                expect(page.get_by_text("19 / 19", exact=True)).to_be_visible(timeout=15000)
                timeline = page.locator("section.panel").filter(has_text="Event timeline")
                expect(timeline.get_by_text("completed", exact=True)).to_be_visible(timeout=15000)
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
                navigate("AI Agents")
                page.get_by_role("button", name="Review my agent").click()
                expect(page.get_by_role("heading", name="Check my agent")).to_be_visible()
                folder = tmp_path / "notebook"
                folder.mkdir()
                (folder / "agent.py").write_text("raise Exception('untrusted')", encoding="utf8")
                (folder / ".env").write_text("PRIVATE", encoding="utf8")
                recording = '{"schema":"cognis.trace.v1","events":[{"tool":"save","state":"executed","inScope":false}]}'
                hidden = folder / "node_modules"
                hidden.mkdir()
                (hidden / "trace.json").write_text(recording, encoding="utf8")
                (folder / "requirements.txt").write_text("PRIVATE==1.0.0", encoding="utf8")
                (folder / "unusual.json").write_text(recording, encoding="utf8")
                local_requests = []

                def local(request):
                    local_requests.append(request.url)

                page.on("request", local)
                with page.expect_file_chooser() as chooser:
                    page.get_by_role("button", name="Choose folder").click()
                chooser.value.set_files(folder)
                expect(page.get_by_text("Add a recording to check behavior")).to_be_visible()
                expect(page.get_by_text("Project overview")).to_be_visible()
                expect(page.get_by_text("Dependency entries", exact=True)).to_be_visible()
                expect(
                    page.get_by_text("Other JSON files excluded · 1", exact=False)
                ).to_be_visible()
                page.get_by_role("button", name="Review selected file").click()
                expect(page.get_by_text("1 decision needs review")).to_be_visible()
                (folder / "my-export.json").write_text(recording, encoding="utf8")
                (folder / "trace.json").write_text(recording, encoding="utf8")
                (folder / "run.json").write_text("bad file", encoding="utf8")
                page.get_by_label("Agent folder").set_input_files(folder)
                expect(page.get_by_text("1 decision needs review")).to_be_visible()
                expect(
                    page.get_by_text("Duplicate recordings skipped · 1", exact=False)
                ).to_be_visible()
                expect(page.get_by_text("1 / 10", exact=True)).to_be_visible()
                expect(page.get_by_text("Results are partial", exact=False)).to_be_visible()
                expect(page.locator("body")).not_to_contain_text("PRIVATE")
                page.get_by_text("Access boundaries", exact=True).click()
                expect(page.get_by_text("T1 · save")).to_be_visible()
                capture("folder-check")
                with page.expect_download() as saved:
                    page.get_by_role("button", name="Download report").click()
                download = saved.value.path().read_text(encoding="utf8")
                assert "PRIVATE" not in download and "agent.py" not in download
                assert '"save"' not in download and "cognis.folder-review.v1" in download
                page.get_by_role("button", name="Clear", exact=True).click()
                # Simulate a local file handle, including a replacement between reads.
                page.evaluate(
                    """text => {
                      window.reads = 0;
                      window.showOpenFilePicker = async () => [{getFile: async () =>
                        new File([++window.reads === 1 ? text : text.replace("false","true")],
                          "run.json", {lastModified: window.reads})}];
                    }""",
                    recording,
                )
                page.get_by_role("button", name="Watch a recording").click()
                expect(page.get_by_text("1 decision needs review")).to_be_visible()
                expect(page.get_by_text("No flags in recorded decisions")).to_be_visible()
                page.get_by_role("button", name="Stop watching").click()
                assert not local_requests
                page.remove_listener("request", local)
                with page.expect_request("**/api/v1/reviews") as submission:
                    page.get_by_role("button", name="Save counts to Reports").click()
                assert "PRIVATE" not in submission.value.post_data
                assert '"save"' not in submission.value.post_data
                expect(page.get_by_role("button", name="Saved · View Reports")).to_be_visible()
                stored = page.evaluate("sessionStorage.getItem('cognis.local-totals.v1')")
                assert "agent.py" not in stored and "PRIVATE" not in stored and "save" not in stored
                page.reload()
                expect(page.get_by_text("Recent local checks", exact=True)).to_be_visible()
                page.get_by_role("button", name="Forget local history").click()
                expect(page.get_by_text("Recent local checks", exact=True)).to_have_count(0)
                page.get_by_role("button", name="More tools").click()
                page.get_by_role("button", name="Run sandbox test").click()
                expect(page.get_by_text("20 / 20", exact=True)).to_be_visible(timeout=15000)
                expect(
                    page.get_by_text("OWASP Agentic Top 10 · 10 / 10 areas exercised")
                ).to_be_visible()
                page.get_by_text("See all 10 areas").click()
                expect(page.get_by_role("cell", name="ASI10", exact=True)).to_be_visible()
                capture("sandbox-coverage")
                page.get_by_role("button", name="Retest improved agent").click()
                expect(page.get_by_text("resolved", exact=True)).to_have_count(8)
                expect(page.get_by_text("+52.27", exact=True)).to_be_visible()
                navigate("Trace Review")
                requests = []

                def recorded(request):
                    requests.append(request.url)

                page.on("request", recorded)
                page.get_by_role("button", name="Try synthetic comparison").click()
                expect(
                    page.get_by_role("heading", name="Synthetic example results")
                ).to_be_visible()
                expect(page.get_by_text("mismatch", exact=True)).to_have_count(2)
                capture("trace-comparison")
                page.get_by_role("button", name="2 flagged").click()
                expect(page.locator("tr:focus")).to_contain_text("Prior approval")
                page.get_by_role("button", name="Clear", exact=True).click()
                expect(page.get_by_text("Synthetic example results")).to_have_count(0)
                fixture = b'{"messages":[{"role":"assistant","tool_calls":[{"type":"function",'
                fixture += b'"function":{"name":"note_lookup","arguments":"PRIVATE"}}]}]}'
                page.get_by_label("Current run", exact=True).set_input_files(
                    {"name": "run.json", "mimeType": "application/json", "buffer": fixture}
                )
                page.get_by_label("Allowed tools", exact=True).fill("notes")
                page.get_by_role("button", name="Review trace", exact=True).click()
                expect(page.get_by_role("heading", name="Local review results")).to_be_visible()
                expect(page.get_by_text("mismatch", exact=True)).to_have_count(1)
                expect(page.get_by_role("cell", name="requested", exact=True)).to_be_visible()
                expect(page.locator("body")).not_to_contain_text("PRIVATE")
                capture("trace-review")
                with page.expect_download() as review:
                    page.get_by_role("button", name="Download review JSON").click()
                contents = review.value.path().read_text(encoding="utf-8")
                assert "note_lookup" not in contents and "PRIVATE" not in contents
                assert "cognis.review.v1" in contents
                page.get_by_label("Allowed tools", exact=True).fill("note_lookup")
                expect(page.get_by_text("Local review results")).to_have_count(0)
                page.get_by_role("button", name="Review trace", exact=True).click()
                expect(page.get_by_text("match", exact=True)).to_have_count(2)
                page.get_by_label("Allowed tools", exact=True).fill("")
                page.get_by_role("button", name="Review trace", exact=True).click()
                expect(page.get_by_role("alert")).to_contain_text("Enter the permitted tools")
                assert not requests
                page.remove_listener("request", recorded)
                page.get_by_label("Allowed tools", exact=True).fill("note_lookup")
                page.get_by_role("button", name="Review trace", exact=True).click()
                page.get_by_role("button", name="Save counts to Reports").click()
                page.get_by_role("button", name="Saved · View Reports").click()
                expect(page.get_by_text("Saved reviews · SQLite")).to_be_visible()
                expect(page.get_by_text("View counts", exact=True)).to_have_count(2)
                page.get_by_text("View counts", exact=True).first.click()
                with page.expect_download() as exported:
                    page.get_by_role("button", name="Download counts").first.click()
                counts = exported.value.path().read_text(encoding="utf8")
                assert "PRIVATE" not in counts and "note_lookup" not in counts
                page.once("dialog", lambda dialog: dialog.accept())
                page.get_by_role("button", name="Delete", exact=True).first.click()
                expect(page.get_by_text("View counts", exact=True)).to_have_count(1)
                navigate("Settings")
                page.get_by_role("button", name="Switch theme", exact=True).last.click()
                expect(page.locator("html")).to_have_attribute("data-theme", "light")
                page.set_viewport_size({"width": 390, "height": 840})
                navigate("Check my agent")
                page.get_by_role("button", name="Try an example").click()
                expect(page.get_by_text("Example loaded")).to_be_visible()
                expect(page.get_by_text("1 decision needs review")).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.get_by_role("button", name="Clear", exact=True).click()
                navigate("AI Agents")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                for label in [
                    "Command Center",
                    "Check my agent",
                    "New Assessment",
                    "Security Findings",
                    "Reports",
                    "ScenarioLab",
                    "Trace Review",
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
