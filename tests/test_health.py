import pytest

from config import ProductionConfig


def test_health_returns_ok_and_database_status(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] == "ok"


def test_swagger_ui_and_openapi_spec_are_available(client):
    ui_response = client.get("/docs/")
    assert ui_response.status_code == 200

    spec_response = client.get("/apispec_1.json")
    assert spec_response.status_code == 200
    spec = spec_response.get_json()
    assert spec["swagger"] == "2.0"
    assert "Bearer" in spec["securityDefinitions"]
    assert "/api/v1/products" in spec["paths"]
    assert "/api/v1/categories" in spec["paths"]
    assert "/api/v1/auth/login" in spec["paths"]


def test_unknown_route_returns_standard_error_envelope(client):
    response = client.get("/api/v1/rota-inexistente")
    assert response.status_code == 404
    body = response.get_json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert "message" in body["error"]


def test_production_config_requires_env_secrets(monkeypatch, app):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        ProductionConfig.init_app(app)

    monkeypatch.setenv("JWT_SECRET_KEY", "prod-secret")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        ProductionConfig.init_app(app)


def test_cors_headers_and_preflight_options(client):
    preflight = client.options(
        "/api/v1/products",
        headers={"Origin": "http://localhost:3000"},
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("Access-Control-Allow-Origin") == "*"
    assert preflight.headers.get("Access-Control-Max-Age") == "600"
    assert "Authorization" in preflight.headers.get("Access-Control-Allow-Headers", "")
    assert "POST" in preflight.headers.get("Access-Control-Allow-Methods", "")


def test_cors_restricts_to_allowed_origins(app):
    app.config["CORS_ORIGINS"] = ["https://fsahardware.vercel.app"]
    client = app.test_client()

    allowed = client.get(
        "/health",
        headers={"Origin": "https://fsahardware.vercel.app"},
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("Access-Control-Allow-Origin") == "https://fsahardware.vercel.app"
    assert allowed.headers.get("Vary") == "Origin"
    assert allowed.headers.get("Access-Control-Max-Age") == "600"

    blocked = client.get(
        "/health",
        headers={"Origin": "https://malicioso.example.com"},
    )
    assert blocked.status_code == 200
    assert "Access-Control-Allow-Origin" not in blocked.headers

