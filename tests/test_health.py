def test_health(client):
    respuesta = client.get("/api/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"ok": True}


def test_sirve_frontend(client):
    respuesta = client.get("/")
    assert respuesta.status_code == 200
    assert "Gestor de Vida" in respuesta.text


def test_tests_no_tocan_data(client):
    from backend import db

    assert str(db.engine.url) == "sqlite://"
