import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize("route", ["connected", "custom", "isolated", "container"])
def test_generic_execution_routes_retired(route):
    response = TestClient(app).post(
        f"/evaluations/{route}", json={"endpoint_url": "https://example.invalid"}
    )
    assert response.status_code == 404
