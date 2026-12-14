from fastapi.testclient import TestClient

from app.main import app


def test_dashboard_modules_and_csp():
    client = TestClient(app)
    page = client.get("/dashboard")
    assert page.status_code == 200 and 'type="module"' in page.text
    for asset in [
        "dashboard.css",
        "dashboard.js",
        "assessments.js",
        "explore.js",
        "ui.js",
        "agent-check.js",
        "agent-view.js",
        "trace-input.js",
        "trace-review.js",
        "trace-view.js",
    ]:
        response = client.get("/static/" + asset)
        assert response.status_code == 200
        assert "innerHTML" not in response.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-content-type-options"] == "nosniff"
