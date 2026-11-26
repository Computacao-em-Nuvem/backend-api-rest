import pytest


def _create_category(client, auth_headers, name="Periféricos"):
    resp = client.post("/api/v1/categories", json={"name": name}, headers=auth_headers)
    return resp.get_json()["data"]["id"]


def test_products_full_crud_and_filters(client, auth_headers):
    cat_id = _create_category(client, auth_headers)

    # Criação exige JWT
    assert (
        client.post(
            "/api/v1/products",
            json={"sku": "MOUSE-01", "name": "Mouse", "price": 99.9, "category_id": cat_id},
        ).status_code
        == 401
    )

    # Criação válida com saldo inicial
    created = client.post(
        "/api/v1/products",
        json={
            "sku": "mouse-001",
            "name": "Mouse Gamer RGB",
            "price": 149.90,
            "category_id": cat_id,
            "quantity": 20,
        },
        headers=auth_headers,
    )
    assert created.status_code == 201
    prod = created.get_json()["data"]
    assert prod["sku"] == "MOUSE-001"
    assert prod["price"] == 149.9
    assert prod["quantity"] == 20
    assert prod["active"] is True
    prod_id = prod["id"]

    # SKU duplicado retorna 409
    dup = client.post(
        "/api/v1/products",
        json={"sku": "MOUSE-001", "name": "Outro", "price": 50, "category_id": cat_id},
        headers=auth_headers,
    )
    assert dup.status_code == 409

    # Listagem pública com filtros
    resp = client.get(f"/api/v1/products?category_id={cat_id}&q=gamer&min_price=100&max_price=200")
    assert resp.status_code == 200
    assert resp.get_json()["meta"]["total"] == 1
    assert resp.get_json()["data"][0]["sku"] == "MOUSE-001"

    # Atualização cadastral
    updated = client.put(
        f"/api/v1/products/{prod_id}",
        json={"name": "Mouse Gamer Pro", "price": 189.90},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["name"] == "Mouse Gamer Pro"
    assert updated.get_json()["data"]["price"] == 189.9

    # PUT não pode alterar estoque diretamente
    bad_put = client.put(
        f"/api/v1/products/{prod_id}", json={"quantity": 999}, headers=auth_headers
    )
    assert bad_put.status_code == 400

    # Soft delete preserva registro mas oculta da listagem padrão
    deleted = client.delete(f"/api/v1/products/{prod_id}", headers=auth_headers)
    assert deleted.status_code == 200
    assert deleted.get_json()["data"]["active"] is False

    assert client.get("/api/v1/products").get_json()["meta"]["total"] == 0
    assert client.get("/api/v1/products?include_inactive=true").get_json()["meta"]["total"] == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"sku": "", "name": "X", "price": 10, "category_id": 1},
        {"sku": "SKU-1", "name": "", "price": 10, "category_id": 1},
        {"sku": "SKU-1", "name": "X", "price": -5, "category_id": 1},
        {"sku": "SKU-1", "name": "X", "price": True, "category_id": 1},
        {"sku": "SKU-1", "name": "X", "price": 10, "category_id": 1, "quantity": -1},
        {"sku": "SKU-1", "name": "X", "price": 10, "category_id": 1, "quantity": False},
    ],
)
def test_create_product_validates_business_rules(client, auth_headers, payload):
    _create_category(client, auth_headers)
    resp = client.post("/api/v1/products", json=payload, headers=auth_headers)
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_create_product_rejects_missing_category(client, auth_headers):
    resp = client.post(
        "/api/v1/products",
        json={"sku": "SKU-999", "name": "Teclado", "price": 250, "category_id": 999},
        headers=auth_headers,
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "NOT_FOUND"


def test_stock_movements_transactional_and_non_negative(client, auth_headers):
    cat_id = _create_category(client, auth_headers, name="Teclados")
    created = client.post(
        "/api/v1/products",
        json={
            "sku": "TEC-001",
            "name": "Teclado Mecânico",
            "price": 350.00,
            "category_id": cat_id,
            "quantity": 10,
        },
        headers=auth_headers,
    )
    prod_id = created.get_json()["data"]["id"]

    # Entrada de +5 -> saldo 15
    in_resp = client.post(
        f"/api/v1/products/{prod_id}/stock",
        json={"type": "IN", "quantity": 5},
        headers=auth_headers,
    )
    assert in_resp.status_code == 201
    assert in_resp.get_json()["data"]["quantity"] == 15

    # Saída de -12 -> saldo 3
    out_resp = client.post(
        f"/api/v1/products/{prod_id}/stock",
        json={"type": "OUT", "quantity": 12},
        headers=auth_headers,
    )
    assert out_resp.status_code == 201
    assert out_resp.get_json()["data"]["quantity"] == 3

    # Saída maior que saldo -> 409 e saldo preservado em 3
    fail_out = client.post(
        f"/api/v1/products/{prod_id}/stock",
        json={"type": "OUT", "quantity": 4},
        headers=auth_headers,
    )
    assert fail_out.status_code == 409
    assert fail_out.get_json()["error"]["code"] == "INSUFFICIENT_STOCK"
    assert client.get(f"/api/v1/products/{prod_id}").get_json()["data"]["quantity"] == 3

    # Histórico auditável exige JWT e registra entrada inicial + IN + OUT (3 registros)
    assert client.get(f"/api/v1/products/{prod_id}/stock/movements").status_code == 401
    history = client.get(f"/api/v1/products/{prod_id}/stock/movements", headers=auth_headers)
    assert history.status_code == 200
    assert history.get_json()["meta"]["total"] == 3

    # Produto inativo não aceita movimentação
    client.delete(f"/api/v1/products/{prod_id}", headers=auth_headers)
    blocked = client.post(
        f"/api/v1/products/{prod_id}/stock",
        json={"type": "IN", "quantity": 1},
        headers=auth_headers,
    )
    assert blocked.status_code == 400
