def test_categories_crud_flow(client, auth_headers):
    # Escrita exige JWT
    assert client.post("/api/v1/categories", json={"name": "Periféricos"}).status_code == 401

    # Criar categoria
    created = client.post(
        "/api/v1/categories", json={"name": "Periféricos"}, headers=auth_headers
    )
    assert created.status_code == 201
    cat_id = created.get_json()["data"]["id"]
    assert created.get_json()["data"]["name"] == "Periféricos"

    # Conflito de nome (case-insensitive)
    dup = client.post("/api/v1/categories", json={"name": "periféricos"}, headers=auth_headers)
    assert dup.status_code == 409
    assert dup.get_json()["error"]["code"] == "CONFLICT"

    # Leitura pública + busca
    listing = client.get("/api/v1/categories?q=perif")
    assert listing.status_code == 200
    assert listing.get_json()["meta"]["total"] == 1

    single = client.get(f"/api/v1/categories/{cat_id}")
    assert single.status_code == 200
    assert single.get_json()["data"]["name"] == "Periféricos"

    # Atualizar
    updated = client.put(
        f"/api/v1/categories/{cat_id}", json={"name": "Mouses e Teclados"}, headers=auth_headers
    )
    assert updated.status_code == 200
    assert updated.get_json()["data"]["name"] == "Mouses e Teclados"

    # Remover
    deleted = client.delete(f"/api/v1/categories/{cat_id}", headers=auth_headers)
    assert deleted.status_code == 200
    assert deleted.get_json()["data"]["deleted"] is True

    assert client.get(f"/api/v1/categories/{cat_id}").status_code == 404


def test_delete_category_blocked_when_products_exist(client, auth_headers):
    cat = client.post("/api/v1/categories", json={"name": "Monitores"}, headers=auth_headers)
    cat_id = cat.get_json()["data"]["id"]

    client.post(
        "/api/v1/products",
        json={
            "sku": "MON-27",
            "name": "Monitor 27 144Hz",
            "price": 1299.90,
            "category_id": cat_id,
            "quantity": 5,
        },
        headers=auth_headers,
    )

    resp = client.delete(f"/api/v1/categories/{cat_id}", headers=auth_headers)
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "CONFLICT"
