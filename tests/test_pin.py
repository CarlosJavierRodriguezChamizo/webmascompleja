def test_sin_pin_acceso_libre(client):
    assert client.get("/api/tareas").status_code == 200


def test_con_pin(client, monkeypatch):
    monkeypatch.setenv("APP_PIN", "1234")
    assert client.get("/api/tareas").status_code == 401
    assert client.get("/api/tareas", headers={"X-App-Pin": "0000"}).status_code == 401
    assert client.get("/api/tareas", headers={"X-App-Pin": "1234"}).status_code == 200
    # El frontend estático no exige PIN (la página debe poder pedirlo).
    assert client.get("/").status_code == 200
