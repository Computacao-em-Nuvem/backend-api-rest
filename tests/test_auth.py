import pytest

from app import create_app
from extensions import db


@pytest.fixture
def client():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def register(client, email="ana@example.com", password="senha-segura"):
    return client.post("/api/v1/auth/register", json={"email": email, "password": password})


def login(client, email="ana@example.com", password="senha-segura"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_creates_user_with_hashed_password(client):
    response = register(client)
    assert response.status_code == 201
    body = response.get_json()
    assert body["email"] == "ana@example.com"
    assert body["role"] == "operator"
    assert "password_hash" not in body

    from models import User

    user = User.query.filter_by(email="ana@example.com").one()
    assert user.password_hash != "senha-segura"
    assert user.check_password("senha-segura")


def test_register_rejects_duplicate_email(client):
    register(client)
    assert register(client, email="ANA@example.com").status_code == 409


@pytest.mark.parametrize("payload", [{}, {"email": "invalido", "password": "senha-segura"},
                                     {"email": "a@b.com", "password": "curta"}])
def test_register_validates_input(client, payload):
    assert client.post("/api/v1/auth/register", json=payload).status_code == 400


def test_login_returns_token_and_profile_requires_it(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    token = response.get_json()["access_token"]

    assert client.get("/api/v1/auth/profile").status_code == 401

    profile = client.get("/api/v1/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.get_json()["email"] == "ana@example.com"


def test_login_rejects_wrong_password(client):
    register(client)
    assert login(client, password="senha-errada").status_code == 401
    assert login(client, email="ninguem@example.com").status_code == 401
