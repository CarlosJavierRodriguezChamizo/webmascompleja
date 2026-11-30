def test_crud_tarea(client, area, crear_tarea):
    tarea = crear_tarea(titulo="Comprar pan", prioridad=1, fecha_limite="2026-12-05")
    assert tarea["estado"] == "pendiente"
    assert tarea["completada_en"] is None
    assert tarea["creada_en"].endswith("Z")

    editada = client.patch(f"/api/tareas/{tarea['id']}", json={"titulo": "Pan integral"}).json()
    assert editada["titulo"] == "Pan integral"

    assert client.delete(f"/api/tareas/{tarea['id']}").status_code == 204
    assert client.get(f"/api/tareas/{tarea['id']}").status_code == 404


def test_completar_fija_y_limpia_fecha(client, crear_tarea):
    tarea = crear_tarea()
    hecha = client.patch(f"/api/tareas/{tarea['id']}", json={"estado": "hecha"}).json()
    assert hecha["completada_en"] is not None
    reabierta = client.patch(f"/api/tareas/{tarea['id']}", json={"estado": "pendiente"}).json()
    assert reabierta["completada_en"] is None


def test_filtros(client, area, crear_tarea):
    otra = client.post("/api/areas", json={"nombre": "Trabajo"}).json()
    crear_tarea(titulo="A")
    crear_tarea(titulo="B", estado="hecha")
    crear_tarea(titulo="C", area_id=otra["id"])

    assert len(client.get("/api/tareas").json()) == 3
    assert [t["titulo"] for t in client.get("/api/tareas?estado=hecha").json()] == ["B"]
    assert [t["titulo"] for t in client.get(f"/api/tareas?area_id={otra['id']}").json()] == ["C"]


def test_validaciones(client, area):
    assert client.post("/api/tareas", json={"titulo": "", "area_id": area["id"]}).status_code == 422
    assert client.post("/api/tareas", json={"titulo": "X", "area_id": 999}).status_code == 422
    malo = {"titulo": "X", "area_id": area["id"], "prioridad": 5}
    assert client.post("/api/tareas", json=malo).status_code == 422


def test_subtareas_un_solo_nivel(client, crear_tarea):
    padre = crear_tarea(titulo="Mudanza")
    hija = crear_tarea(titulo="Cajas", parent_id=padre["id"])
    nieta = {"titulo": "Cinta", "area_id": padre["area_id"], "parent_id": hija["id"]}
    assert client.post("/api/tareas", json=nieta).status_code == 422

    # Una tarea con subtareas no puede convertirse en subtarea.
    otra = crear_tarea(titulo="Otra")
    assert (
        client.patch(f"/api/tareas/{padre['id']}", json={"parent_id": otra["id"]}).status_code
        == 422
    )
    # Ni ser su propia subtarea.
    assert (
        client.patch(f"/api/tareas/{otra['id']}", json={"parent_id": otra["id"]}).status_code == 422
    )


def test_borrado_en_cascada(client, crear_tarea):
    padre = crear_tarea(titulo="Mudanza")
    hijas = [crear_tarea(titulo=f"Sub {i}", parent_id=padre["id"]) for i in range(3)]
    suelta = crear_tarea(titulo="Suelta")

    assert client.delete(f"/api/tareas/{padre['id']}").status_code == 204
    for hija in hijas:
        assert client.get(f"/api/tareas/{hija['id']}").status_code == 404
    assert [t["id"] for t in client.get("/api/tareas").json()] == [suelta["id"]]


def test_foreign_keys_activadas(engine):
    with engine.connect() as conexion:
        assert conexion.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1


def test_indices(engine):
    from sqlalchemy import inspect

    indexadas = {i["column_names"][0] for i in inspect(engine).get_indexes("tarea")}
    assert {"area_id", "estado", "fecha_limite", "parent_id"} <= indexadas
