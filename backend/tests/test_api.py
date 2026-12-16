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
