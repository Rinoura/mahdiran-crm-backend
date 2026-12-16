def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_openapi_docs_available(client):
    res = client.get("/openapi.json")
    assert res.status_code == 200
    assert "paths" in res.json()


def test_guides_public_list_works(client):
    res = client.get("/api/v1/guides")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
