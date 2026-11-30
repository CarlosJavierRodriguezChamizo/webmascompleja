def test_crud_area(client):
    creada = client.post("/api/areas", json={"nombre": "Salud", "color": "#ff0000"}).json()
    assert creada["nombre"] == "Salud"
    assert client.get(f"/api/areas/{creada['id']}").json() == creada

    editada = client.patch(f"/api/areas/{creada['id']}", json={"nombre": "Deporte"}).json()
    assert editada["nombre"] == "Deporte"
    assert [a["nombre"] for a in client.get("/api/areas").json()] == ["Deporte"]

    assert client.delete(f"/api/areas/{creada['id']}").status_code == 204
    assert client.get(f"/api/areas/{creada['id']}").status_code == 404


def test_nombre_duplicado(client, area):
    assert client.post("/api/areas", json={"nombre": "Casa"}).status_code == 409


def test_no_borra_area_con_tareas(client, area, crear_tarea):
    crear_tarea()
    assert client.delete(f"/api/areas/{area['id']}").status_code == 409
