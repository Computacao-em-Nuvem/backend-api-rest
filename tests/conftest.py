import pytest

from app import create_app
from extensions import db


@pytest.fixture
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    client.post(
        "/api/v1/auth/register",
        json={"name": "Operador Teste", "email": "op@fsahardware.com", "password": "senha-segura"},
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "op@fsahardware.com", "password": "senha-segura"},
    )
    token = login.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
