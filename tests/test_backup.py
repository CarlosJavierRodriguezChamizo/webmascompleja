def test_ida_y_vuelta(client, area, crear_tarea):
    padre = crear_tarea(titulo="Mudanza", fecha_limite="2026-12-20")
    crear_tarea(titulo="Cajas", parent_id=padre["id"], estado="hecha")
    exportado = client.get("/api/export").json()

    # Se borra todo y se importa de nuevo.
    client.delete(f"/api/tareas/{padre['id']}")
    client.delete(f"/api/areas/{area['id']}")
    assert client.get("/api/tareas").json() == []

    respuesta = client.post("/api/import", json=exportado)
    assert respuesta.json() == {"areas": 1, "tareas": 2}

    reexportado = client.get("/api/export").json()
    assert reexportado["areas"] == exportado["areas"]
    assert reexportado["tareas"] == exportado["tareas"]


def test_import_reemplaza(client, crear_tarea):
    crear_tarea(titulo="Vieja")
    vacio = {"version": 1, "areas": [], "tareas": []}
    assert client.post("/api/import", json=vacio).status_code == 200
    assert client.get("/api/tareas").json() == []


def test_import_rechaza_json_incoherente(client, area, crear_tarea):
    crear_tarea(titulo="Se conserva")
    exportado = client.get("/api/export").json()
    tarea = {**exportado["tareas"][0], "id": 50, "parent_id": 99}
    malo = {**exportado, "tareas": [*exportado["tareas"], tarea]}
    assert client.post("/api/import", json=malo).status_code == 422

    sin_area = {**exportado, "areas": []}
    assert client.post("/api/import", json=sin_area).status_code == 422
    # Nada cambió tras los fallos.
    assert [t["titulo"] for t in client.get("/api/tareas").json()] == ["Se conserva"]
