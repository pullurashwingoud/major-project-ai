import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def create_account(client, email):
    response = client.post("/api/auth/register", json={"email": email, "password": "strong-password-123"})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_register_and_dashboard_are_connected_to_persisted_simulation(client):
    token = create_account(client, "cloud@example.com")
    response = client.get("/api/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "simulation"
    assert body["total_resources"] == 3
    assert body["resources"][0]["metrics"]["source"] == "simulation"


def test_resource_metrics_are_isolated_by_account(client):
    owner_token = create_account(client, "owner@example.com")
    other_token = create_account(client, "other@example.com")
    resource_id = client.get("/api/resources", headers={"Authorization": f"Bearer {owner_token}"}).json()[0]["id"]
    response = client.get(f"/api/resources/{resource_id}/metrics", headers={"Authorization": f"Bearer {other_token}"})
    assert response.status_code == 404



def test_prediction_run_and_history_are_persisted(client):
    token = create_account(client, "forecast@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    run = client.post("/api/predictions/run", headers=headers)
    assert run.status_code == 200
    assert run.json()["run_id"] > 0
    history = client.get("/api/predictions/history", headers=headers)
    assert history.status_code == 200
    assert history.json()["items"][0]["result"]["horizon_steps"] == 6


def test_chat_stream_returns_grounded_reply_and_persists_history(client):
    token = create_account(client, "assistant@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    response = client.post("/api/chat/stream", headers=headers, json={"question": "What is my CPU usage?"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert '"type": "token"' in response.text
    history = client.get("/api/chat/history", headers=headers).json()["items"]
    assert [item["role"] for item in history] == ["user", "assistant"]
    assert "stored resource samples" in history[-1]["content"]
