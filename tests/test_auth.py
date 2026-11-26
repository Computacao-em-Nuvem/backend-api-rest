import pytest

from models import User


def register(client, email="ana@example.com", password="senha-segura", name="Ana"):
    return client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def login(client, email="ana@example.com", password="senha-segura"):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def test_register_creates_user_with_hashed_password(client):
    response = register(client)
    assert response.status_code == 201
    body = response.get_json()["data"]
    assert body["email"] == "ana@example.com"
    assert body["role"] == "operator"
    assert "password_hash" not in body

    user = User.query.filter_by(email="ana@example.com").one()
    assert user.password_hash != "senha-segura"
    assert user.check_password("senha-segura")


def test_register_rejects_duplicate_email(client):
    register(client)
    response = register(client, email="ANA@example.com")
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "CONFLICT"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "invalido", "password": "senha-segura"},
        {"email": "a@b.com", "password": "curta"},
    ],
)
def test_register_validates_input(client, payload):
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_returns_token_and_profile_requires_it(client):
    register(client)
    response = login(client)
    assert response.status_code == 200
    data = response.get_json()["data"]
    token = data["access_token"]
    assert data["token_type"] == "Bearer"
    assert data["user"]["email"] == "ana@example.com"

    unauth = client.get("/api/v1/auth/profile")
    assert unauth.status_code == 401
    assert unauth.get_json()["error"]["code"] == "UNAUTHORIZED"

    profile = client.get("/api/v1/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.get_json()["data"]["email"] == "ana@example.com"


def test_login_rejects_wrong_password(client):
    register(client)
    wrong_pw = login(client, password="senha-errada")
    assert wrong_pw.status_code == 401
    assert wrong_pw.get_json()["error"]["code"] == "INVALID_CREDENTIALS"

    unknown_email = login(client, email="ninguem@example.com")
    assert unknown_email.status_code == 401
    assert unknown_email.get_json()["error"]["code"] == "INVALID_CREDENTIALS"
