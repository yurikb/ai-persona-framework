from fastapi.testclient import TestClient

from persona_framework.api.main import create_app


def test_api_flow(settings):
    client = TestClient(create_app(settings))

    assert client.get("/health").json()["status"] == "ok"

    created = client.post("/tasks", json={"title": "t", "description": "d"})
    assert created.status_code == 201
    task_id = created.json()["id"]

    run = client.post(f"/tasks/{task_id}/run")
    assert run.status_code == 200
    assert run.json()["status"] in ("completed", "awaiting_approval")

    assert client.get("/tasks").status_code == 200
    assert client.get("/executions").status_code == 200
    assert client.get("/tasks/does-not-exist").status_code == 404


def test_api_error_envelope(settings):
    client = TestClient(create_app(settings))
    response = client.get("/tasks/missing")
    assert response.status_code == 404
    assert "error" in response.json()