// Renderizado: siempre textContent/createElement, NUNCA innerHTML con datos (regla anti-XSS).

const estado = { areas: [], tareas: [], filtro: "", ia: false, descripcionPropuesta: "" };
const PRIORIDADES = { 1: "Alta", 2: "Media", 3: "Baja" };
const $ = (selector) => document.querySelector(selector);

// ---------- utilidades ----------

function el(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (clave === "class") nodo.className = valor;
    else if (clave === "text") nodo.textContent = valor;
    else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else nodo.setAttribute(clave, valor);
  }
  for (const hijo of hijos) if (hijo) nodo.append(hijo);
  return nodo;
}

function vaciar(nodo) {
  nodo.replaceChildren();
}

function mostrarAviso(texto, tipo = "error") {
  const aviso = $("#aviso");
  aviso.textContent = texto;
  aviso.classList.toggle("info", tipo === "info");
  aviso.hidden = false;
  clearTimeout(mostrarAviso.temporizador);
  mostrarAviso.temporizador = setTimeout(() => (aviso.hidden = true), 5000);
}

async function intentar(accion) {
  try {
    await accion();
  } catch (error) {
    mostrarAviso(error.message);
  }
}

function hoyLocal() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

function formatearFecha(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("es-ES", { day: "numeric", month: "short" });
}

function rellenarSelectAreas(select, seleccionada) {
  vaciar(select);
  for (const area of estado.areas) {
    const opcion = el("option", { value: area.id, text: area.nombre });
    if (area.id === seleccionada) opcion.selected = true;
    select.append(opcion);
  }
}

// ---------- carga ----------

async function cargar() {
  const [areas, tareas] = await Promise.all([api("GET", "/areas"), api("GET", "/tareas")]);
  estado.areas = areas;
  estado.tareas = tareas;
  pintar();
}

// ---------- pintado ----------

function pintar() {
  pintarAreas();
  rellenarSelectAreas($("#form-tarea [name=area_id]"), Number($("#form-tarea [name=area_id]").value));
  pintarTablero();
}

function pintarAreas() {
  const lista = $("#lista-areas");
  vaciar(lista);
  for (const area of estado.areas) {
    const punto = el("span", { class: "punto" });
    punto.style.background = area.color;
    lista.append(
      el(
        "li",
        {},
        punto,
        el("span", { class: "nombre", text: area.nombre }),
        el("button", {
          type: "button",
          class: "icono peligro",
          "aria-label": `Borrar área ${area.nombre}`,
          text: "✕",
          onclick: () =>
            intentar(async () => {
              if (!confirm(`¿Borrar el área «${area.nombre}»?`)) return;
              await api("DELETE", `/areas/${area.id}`);
              await cargar();
            }),
        }),
      ),
    );
  }
  if (estado.areas.length === 0) {
    lista.append(el("li", { class: "nota", text: "Aún no hay áreas." }));
  }
}

function pasaFiltro(tarea) {
  return !estado.filtro || tarea.estado === estado.filtro;
}

function ordenar(a, b) {
  if (a.estado === "hecha" && b.estado !== "hecha") return 1;
  if (b.estado === "hecha" && a.estado !== "hecha") return -1;
  const fa = a.fecha_limite || "9999-12-31";
  const fb = b.fecha_limite || "9999-12-31";
  return fa.localeCompare(fb) || a.prioridad - b.prioridad || a.id - b.id;
}

function pintarTablero() {
  const tablero = $("#tablero");
  vaciar(tablero);

  if (estado.areas.length === 0) {
    tablero.append(
      el(
        "div",
        { class: "vacio" },
        el("p", { text: "Bienvenido. Empieza creando un área (por ejemplo «Casa» o «Trabajo»)." }),
        el("button", {
          type: "button",
          text: "Crear mi primera área",
          onclick: () => {
            $("#ajustes").hidden = false;
            $("#btn-ajustes").setAttribute("aria-expanded", "true");
            $("#form-area [name=nombre]").focus();
          },
        }),
      ),
    );
    return;
  }

  const hijasDe = new Map();
  for (const t of estado.tareas) {
    if (t.parent_id !== null) {
      if (!hijasDe.has(t.parent_id)) hijasDe.set(t.parent_id, []);
      hijasDe.get(t.parent_id).push(t);
    }
  }

  let algunaVisible = false;
  for (const area of estado.areas) {
    // Un padre se muestra si él o alguna subtarea pasa el filtro.
    const padres = estado.tareas
      .filter((t) => t.area_id === area.id && t.parent_id === null)
      .filter((t) => pasaFiltro(t) || (hijasDe.get(t.id) || []).some(pasaFiltro))
      .sort(ordenar);
    if (padres.length === 0) continue;
    algunaVisible = true;

    const punto = el("span", { class: "punto" });
    punto.style.background = area.color;
    const lista = el("ul", { class: "tareas" });
    for (const padre of padres) {
      const hijas = (hijasDe.get(padre.id) || []).filter(pasaFiltro).sort(ordenar);
      lista.append(pintarTarea(padre, hijas));
    }
    tablero.append(
      el(
        "section",
        { class: "panel" },
        el("h3", {}, punto, el("span", { text: area.nombre }), el("span", { class: "contador", text: `(${padres.length})` })),
        lista,
      ),
    );
  }

  if (!algunaVisible) {
    const mensajes = {
      "": "No hay tareas todavía. Escribe la primera arriba (atajo: N).",
      pendiente: "No hay tareas pendientes. ¡Todo al día!",
      en_curso: "No hay tareas en curso.",
      hecha: "Aún no has completado ninguna tarea.",
    };
    tablero.append(el("p", { class: "vacio", text: mensajes[estado.filtro] }));
  }
}

function pintarTarea(tarea, hijas = []) {
  const casilla = el("input", { type: "checkbox", "aria-label": `Completar ${tarea.titulo}` });
  casilla.checked = tarea.estado === "hecha";
  casilla.addEventListener("change", () =>
    intentar(async () => {
      await api("PATCH", `/tareas/${tarea.id}`, { estado: casilla.checked ? "hecha" : "pendiente" });
      await cargar();
    }),
  );

  const meta = el("div", { class: "meta" });
  meta.append(el("span", { class: `prio-${tarea.prioridad}`, text: `● ${PRIORIDADES[tarea.prioridad]}` }));
  if (tarea.estado === "en_curso") meta.append(el("span", { text: "En curso" }));
  if (tarea.fecha_limite) {
    const vencida = tarea.estado !== "hecha" && tarea.fecha_limite < hoyLocal();
    meta.append(el("span", { class: vencida ? "vencida" : "", text: `📅 ${formatearFecha(tarea.fecha_limite)}` }));
  }
  if (tarea.descripcion) meta.append(el("span", { text: tarea.descripcion.slice(0, 80) }));

  const acciones = [];
  if (tarea.parent_id === null && estado.ia && tarea.estado !== "hecha") {
    acciones.push(
      el("button", {
        type: "button",
        class: "icono",
        "aria-label": `Descomponer con IA ${tarea.titulo}`,
        title: "Descomponer con IA",
        text: "✨",
        onclick: (evento) => descomponerConIA(tarea, evento.currentTarget),
      }),
    );
  }
  if (tarea.parent_id === null) {
    acciones.push(
      el("button", {
        type: "button",
        class: "icono",
        "aria-label": `Añadir subtarea a ${tarea.titulo}`,
        title: "Añadir subtarea",
        text: "＋",
        onclick: () => crearSubtarea(tarea),
      }),
    );
  }
  acciones.push(
    el("button", { type: "button", class: "icono", "aria-label": `Editar ${tarea.titulo}`, title: "Editar", text: "✎", onclick: () => abrirEdicion(tarea) }),
    el("button", {
      type: "button",
      class: "icono peligro",
      "aria-label": `Borrar ${tarea.titulo}`,
      title: "Borrar",
      text: "✕",
      onclick: () =>
        intentar(async () => {
          const extra = tarea.parent_id === null && estado.tareas.some((t) => t.parent_id === tarea.id) ? " y sus subtareas" : "";
          if (!confirm(`¿Borrar «${tarea.titulo}»${extra}?`)) return;
          await api("DELETE", `/tareas/${tarea.id}`);
          await cargar();
        }),
    }),
  );

  const item = el(
    "li",
    {},
    el("div", { class: `tarea${tarea.estado === "hecha" ? " hecha" : ""}` }, casilla, el("div", { class: "cuerpo" }, el("div", { class: "titulo", text: tarea.titulo }), meta), ...acciones),
  );
  if (hijas.length) {
    const sub = el("ul", { class: "subtareas" });
    for (const hija of hijas) sub.append(pintarTarea(hija));
    item.append(sub);
  }
  return item;
}

// ---------- acciones ----------

function crearSubtarea(padre) {
  const titulo = prompt(`Nueva subtarea de «${padre.titulo}»:`);
  if (!titulo || !titulo.trim()) return;
  intentar(async () => {
    await api("POST", "/tareas", { titulo: titulo.trim(), area_id: padre.area_id, parent_id: padre.id });
    await cargar();
  });
}

let tareaEditando = null;

function abrirEdicion(tarea) {
  tareaEditando = tarea;
  const form = $("#form-editar");
  form.titulo.value = tarea.titulo;
  form.descripcion.value = tarea.descripcion;
  rellenarSelectAreas(form.area_id, tarea.area_id);
  form.area_id.disabled = tarea.parent_id !== null; // la subtarea sigue el área del padre
  form.estado.value = tarea.estado;
  form.prioridad.value = String(tarea.prioridad);
  form.fecha_limite.value = tarea.fecha_limite || "";
  $("#dialogo-editar").showModal();
}

$("#form-editar").addEventListener("submit", (evento) => {
  const form = evento.target;
  const cambios = {
    titulo: form.titulo.value.trim(),
    descripcion: form.descripcion.value,
    estado: form.estado.value,
    prioridad: Number(form.prioridad.value),
    fecha_limite: form.fecha_limite.value || null,
  };
  if (!form.area_id.disabled) cambios.area_id = Number(form.area_id.value);
  const id = tareaEditando.id;
  intentar(async () => {
    await api("PATCH", `/tareas/${id}`, cambios);
    await cargar();
  });
});

$("#btn-cancelar").addEventListener("click", () => $("#dialogo-editar").close());

$("#form-tarea").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const form = evento.target;
  const datos = {
    titulo: form.titulo.value.trim(),
    area_id: Number(form.area_id.value),
    prioridad: Number(form.prioridad.value),
    fecha_limite: form.fecha_limite.value || null,
    descripcion: estado.descripcionPropuesta,
  };
  if (!datos.titulo) return;
  if (!datos.area_id) return mostrarAviso("Crea primero un área en Ajustes.");
  intentar(async () => {
    await api("POST", "/tareas", datos);
    form.titulo.value = "";
    form.fecha_limite.value = "";
    estado.descripcionPropuesta = "";
    await cargar();
    form.titulo.focus();
  });
});

$("#form-area").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const form = evento.target;
  intentar(async () => {
    await api("POST", "/areas", { nombre: form.nombre.value.trim(), color: form.color.value });
    form.nombre.value = "";
    await cargar();
  });
});

for (const boton of document.querySelectorAll(".filtros button")) {
  boton.addEventListener("click", () => {
    estado.filtro = boton.dataset.estado;
    for (const b of document.querySelectorAll(".filtros button")) b.classList.toggle("activo", b === boton);
    pintarTablero();
  });
}

$("#btn-ajustes").addEventListener("click", () => {
  const panel = $("#ajustes");
  panel.hidden = !panel.hidden;
  $("#btn-ajustes").setAttribute("aria-expanded", String(!panel.hidden));
});

$("#btn-exportar").addEventListener("click", () =>
  intentar(async () => {
    const datos = await api("GET", "/export");
    const blob = new Blob([JSON.stringify(datos, null, 2)], { type: "application/json" });
    const enlace = el("a", { href: URL.createObjectURL(blob), download: `gestor-${hoyLocal()}.json` });
    enlace.click();
    URL.revokeObjectURL(enlace.href);
  }),
);

$("#input-importar").addEventListener("change", (evento) => {
  const archivo = evento.target.files[0];
  evento.target.value = "";
  if (!archivo) return;
  if (!confirm("Importar reemplaza TODOS los datos actuales. ¿Continuar?")) return;
  intentar(async () => {
    let datos;
    try {
      datos = JSON.parse(await archivo.text());
    } catch {
      throw new Error("El archivo no es un JSON válido");
    }
    const resultado = await api("POST", "/import", datos);
    mostrarAviso(`Importadas ${resultado.areas} áreas y ${resultado.tareas} tareas.`);
    await cargar();
  });
});

intentar(cargar);
intentar(comprobarIA);

// ---------- Dashboard ----------

const DIAS = ["L", "M", "X", "J", "V", "S", "D"];

$("#vista-dashboard").hidden = true;
for (const boton of document.querySelectorAll(".pestanas button")) {
  boton.addEventListener("click", () => {
    const vista = boton.dataset.vista;
    for (const b of document.querySelectorAll(".pestanas button")) {
      b.classList.toggle("activo", b === boton);
      if (b === boton) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    }
    $("#vista-tareas").hidden = vista !== "tareas";
    $("#vista-dashboard").hidden = vista !== "dashboard";
    if (vista === "dashboard") intentar(cargarDashboard);
  });
}

async function cargarDashboard() {
  const datos = await api("GET", "/stats");
  const t = datos.totales;
  $("#dash-semana").textContent =
    `Semana ${datos.semana.numero} · del ${formatearFecha(datos.semana.inicio)} al ${formatearFecha(datos.semana.fin)}`;
  $("#t-abiertas").textContent = t.pendientes + t.en_curso;
  $("#t-vencidas").textContent = t.vencidas;
  $("#t-vencidas").parentElement.classList.toggle("alerta", t.vencidas > 0);
  $("#t-semana").textContent = datos.hechas_esta_semana;
  $("#t-racha").textContent = datos.racha_dias;
  pintarGraficoDias(datos.hechas_por_dia, datos.hoy);
  pintarTablaAreas(datos.por_area, t);
  await cargarRevisiones();
}

function pintarGraficoDias(dias, hoy) {
  const grafico = $("#grafico-dias");
  vaciar(grafico);
  const maximo = Math.max(1, ...dias.map((d) => d.hechas));
  grafico.setAttribute("aria-label", dias.map((d, i) => `${DIAS[i]}: ${d.hechas}`).join(", "));
  const tooltip = el("div", { class: "tooltip", hidden: "" });

  dias.forEach((dia, i) => {
    const barra = el("div", { class: "barra" });
    barra.style.height = `${(dia.hechas / maximo) * 100}%`;
    const texto = `${formatearFecha(dia.fecha)}: ${dia.hechas} ${dia.hechas === 1 ? "hecha" : "hechas"}`;
    const columna = el(
      "div",
      { class: `barra-col${dia.fecha === hoy ? " hoy" : ""}`, tabindex: "0", "aria-label": texto },
      el("div", { class: "barra-zona" }, barra),
      el("span", { class: "barra-dia", text: DIAS[i] }),
    );
    const mostrar = () => {
      tooltip.textContent = texto;
      tooltip.hidden = false;
      const caja = grafico.getBoundingClientRect();
      const col = columna.getBoundingClientRect();
      const izquierda = Math.min(Math.max(col.left + col.width / 2 - caja.left, 50), caja.width - 50);
      tooltip.style.left = `${izquierda}px`;
      tooltip.style.top = `${barra.getBoundingClientRect().top - caja.top - 6}px`;
    };
    columna.addEventListener("mouseenter", mostrar);
    columna.addEventListener("focus", mostrar);
    columna.addEventListener("mouseleave", () => (tooltip.hidden = true));
    columna.addEventListener("blur", () => (tooltip.hidden = true));
    grafico.append(columna);
  });
  grafico.append(tooltip);
}

function pintarTablaAreas(areas, totales) {
  const cuerpo = $("#tabla-areas");
  vaciar(cuerpo);
  const celdas = (c) => [
    el("td", { text: c.pendientes }),
    el("td", { text: c.en_curso }),
    el("td", { class: c.vencidas > 0 ? "vencida" : "", text: c.vencidas }),
    el("td", { text: c.hechas }),
  ];
  for (const area of areas) {
    const punto = el("span", { class: "punto" });
    punto.style.background = area.color;
    cuerpo.append(el("tr", {}, el("td", {}, el("span", { class: "celda-area" }, punto, el("span", { text: area.nombre }))), ...celdas(area)));
  }
  if (areas.length === 0) cuerpo.append(el("tr", {}, el("td", { colspan: "5", class: "vacio", text: "Sin áreas todavía." })));
  const pie = $("#tabla-total");
  vaciar(pie);
  pie.append(el("tr", {}, el("td", { text: "Total" }), ...celdas(totales)));
}

// ---------- IA (solo propone; guardar siempre lo confirma el usuario) ----------

async function comprobarIA() {
  const datos = await api("GET", "/ia/estado");
  estado.ia = datos.disponible;
  $("#panel-ia").hidden = !estado.ia;
  $("#nota-ia").hidden = estado.ia;
  pintarTablero();
}

async function conCarga(boton, texto, accion) {
  const original = boton.textContent;
  boton.disabled = true;
  boton.textContent = texto;
  try {
    await accion();
  } catch (error) {
    mostrarAviso(error.message);
  } finally {
    boton.disabled = false;
    boton.textContent = original;
  }
}

$("#texto-captura").addEventListener("input", (evento) => {
  $("#contador-captura").textContent = `${evento.target.value.length}/500`;
});

$("#form-captura").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const texto = $("#texto-captura").value.trim();
  if (!texto) return;
  conCarga($("#btn-captura"), "Pensando…", async () => {
    const propuesta = await api("POST", "/ia/captura", { texto });
    const form = $("#form-tarea");
    form.titulo.value = propuesta.titulo;
    if (propuesta.area_id) form.area_id.value = String(propuesta.area_id);
    form.prioridad.value = String(propuesta.prioridad);
    form.fecha_limite.value = propuesta.fecha_limite || "";
    estado.descripcionPropuesta = propuesta.descripcion;
    $("#texto-captura").value = "";
    $("#contador-captura").textContent = "0/500";
    mostrarAviso(
      propuesta.area_id
        ? "Propuesta lista: revísala y pulsa «Añadir» para guardarla."
        : "Propuesta lista: elige el área, revísala y pulsa «Añadir».",
      "info",
    );
    form.titulo.focus();
  });
});

$("#btn-hoy").addEventListener("click", (evento) =>
  conCarga(evento.currentTarget, "Pensando…", async () => {
    const datos = await api("POST", "/ia/hoy");
    const caja = $("#resultado-hoy");
    vaciar(caja);
    caja.append(el("p", { text: datos.resumen }));
    if (datos.tareas.length) {
      const lista = el("ol");
      for (const t of datos.tareas) {
        lista.append(el("li", {}, el("span", { text: t.titulo }), el("span", { class: "motivo", text: t.motivo })));
      }
      caja.append(lista);
    }
    if (datos.enviadas >= 50) caja.append(el("p", { class: "nota", text: "Se analizaron las 50 tareas más urgentes." }));
    caja.hidden = false;
  }),
);

let propuestaSubtareas = null;

function descomponerConIA(tarea, boton) {
  conCarga(boton, "…", async () => {
    const datos = await api("POST", `/ia/descomponer/${tarea.id}`);
    propuestaSubtareas = { tarea, subtareas: datos.subtareas };
    $("#titulo-subtareas").textContent = `Subtareas para «${tarea.titulo}»`;
    const lista = $("#lista-propuestas");
    vaciar(lista);
    datos.subtareas.forEach((sub, i) => {
      const casilla = el("input", { type: "checkbox", "data-indice": String(i) });
      casilla.checked = true;
      lista.append(el("li", {}, el("label", {}, casilla, el("span", { text: sub.titulo }))));
    });
    $("#dialogo-subtareas").showModal();
  });
}

$("#form-subtareas").addEventListener("submit", () => {
  if (!propuestaSubtareas) return;
  const { tarea, subtareas } = propuestaSubtareas;
  const elegidas = [...document.querySelectorAll("#lista-propuestas input:checked")].map((c) => subtareas[Number(c.dataset.indice)]);
  propuestaSubtareas = null;
  intentar(async () => {
    for (const sub of elegidas) {
      await api("POST", "/tareas", { titulo: sub.titulo, prioridad: sub.prioridad, area_id: tarea.area_id, parent_id: tarea.id });
    }
    await cargar();
  });
});

$("#btn-cancelar-subtareas").addEventListener("click", () => {
  propuestaSubtareas = null;
  $("#dialogo-subtareas").close();
});

// ---------- Revisión semanal ----------

const revisiones = { lista: [], actual: null, vista: null };

function etiquetaSemana(clave) {
  const [anio, semana] = clave.split("-W");
  return `Semana ${Number(semana)} de ${anio}`;
}

async function cargarRevisiones(semanaElegida) {
  const [lista, actual] = await Promise.all([api("GET", "/revisiones"), api("GET", "/revisiones/actual")]);
  revisiones.lista = lista;
  revisiones.actual = actual;
  const select = $("#sel-revision");
  vaciar(select);
  for (const r of lista) select.append(el("option", { value: r.semana, text: etiquetaSemana(r.semana) }));
  select.hidden = lista.length < 2;
  const clave = semanaElegida || actual?.semana || lista[0]?.semana;
  if (clave) select.value = clave;
  pintarRevision(lista.find((r) => r.semana === clave) || null);
}

$("#sel-revision").addEventListener("change", (evento) =>
  pintarRevision(revisiones.lista.find((r) => r.semana === evento.target.value) || null),
);

function textoPropuesta(p) {
  const fecha = p.fecha_limite ? formatearFecha(p.fecha_limite) : null;
  if (p.tipo === "fecha") return `Mover «${p.tarea_titulo ?? `#${p.tarea_id}`}» al ${fecha}`;
  if (p.tipo === "prioridad") return `Poner «${p.tarea_titulo ?? `#${p.tarea_id}`}» en prioridad ${PRIORIDADES[p.prioridad].toLowerCase()}`;
  const area = estado.areas.find((a) => a.id === p.area_id)?.nombre ?? "?";
  return `Nueva tarea en ${area}: «${p.titulo}»${fecha ? ` para el ${fecha}` : ""}`;
}

function pintarRevision(revision) {
  revisiones.vista = revision;
  const caja = $("#revision-contenido");
  vaciar(caja);
  const esActual = revision && revisiones.actual && revision.semana === revisiones.actual.semana;
  $("#btn-revision").hidden = !estado.ia || Boolean(revisiones.actual);
  $("#btn-regenerar").hidden = !estado.ia || !esActual;

  if (!revision) {
    caja.append(
      el("p", {
        class: "nota",
        text: estado.ia
          ? "Aún no hay revisión de esta semana. Se genera una vez y queda guardada para releerla."
          : "No hay revisiones guardadas. Activa la IA para generarlas.",
      }),
    );
    return;
  }

  const c = revision.cifras;
  const creada = new Date(revision.creada_en).toLocaleString("es-ES", { weekday: "long", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  caja.append(
    el("p", { class: "nota", text: `${etiquetaSemana(revision.semana)} · generada el ${creada}` }),
    el("p", { class: "nota", text: `${c.hechas} hechas · ${c.abiertas} abiertas · ${c.vencidas} vencidas` }),
    el("p", { class: "revision-resumen", text: revision.resumen }),
  );

  if (revision.propuestas.length === 0) {
    caja.append(el("p", { class: "nota", text: "Sin propuestas para la semana que viene." }));
    return;
  }
  caja.append(el("h3", { text: "Propuestas" }));
  const lista = el("ul", { class: "propuestas" });
  revision.propuestas.forEach((p, i) => {
    const pie = el("div", { class: "fila" });
    if (p.estado === "pendiente") {
      pie.append(
        el("button", { type: "button", class: "secundario", text: "Descartar", onclick: (e) => decidirPropuesta(revision.semana, i, "descartar", e.currentTarget) }),
        el("button", { type: "button", text: "Aplicar", onclick: (e) => decidirPropuesta(revision.semana, i, "aplicar", e.currentTarget) }),
      );
    } else {
      pie.append(el("span", { class: "etiqueta-estado", text: p.estado === "aplicada" ? "✓ Aplicada" : "Descartada" }));
    }
    lista.append(el("li", { class: `propuesta ${p.estado}` }, el("span", { class: "que", text: textoPropuesta(p) }), el("span", { class: "motivo", text: p.motivo }), pie));
  });
  caja.append(lista);
}

function decidirPropuesta(semana, indice, accion, boton) {
  conCarga(boton, "…", async () => {
    await api("POST", `/revisiones/${semana}/propuestas/${indice}/${accion}`);
    await cargar();
    await cargarDashboard();
    $("#sel-revision").value = semana;
    pintarRevision(revisiones.lista.find((r) => r.semana === semana) || null);
  });
}

function generarRevision(regenerar, boton) {
  conCarga(boton, "Pensando…", async () => {
    await api("POST", `/ia/revision${regenerar ? "?regenerar=true" : ""}`);
    await cargarRevisiones();
  });
}

$("#btn-revision").addEventListener("click", (e) => generarRevision(false, e.currentTarget));
$("#btn-regenerar").addEventListener("click", (e) => {
  if (!confirm("¿Generar de nuevo la revisión de esta semana? Se sustituirá la guardada y sus propuestas.")) return;
  generarRevision(true, e.currentTarget);
});

// ---------- Atajos de teclado ----------

function irAVista(vista) {
  document.querySelector(`.pestanas [data-vista=${vista}]`).click();
}

function abrirAtajos() {
  $("#dialogo-atajos").showModal();
}

$("#btn-atajos").addEventListener("click", abrirAtajos);

const ATAJOS = {
  n: () => {
    irAVista("tareas");
    $("#form-tarea [name=titulo]").focus();
  },
  c: () => {
    if (!estado.ia) return mostrarAviso("La IA está desactivada: añade ANTHROPIC_API_KEY en .env.");
    irAVista("tareas");
    $("#texto-captura").focus();
  },
  1: () => irAVista("tareas"),
  2: () => irAVista("dashboard"),
  a: () => $("#btn-ajustes").click(),
  t: () => document.querySelector('.filtros [data-estado=""]').click(),
  p: () => document.querySelector(".filtros [data-estado=pendiente]").click(),
  e: () => document.querySelector(".filtros [data-estado=en_curso]").click(),
  h: () => document.querySelector(".filtros [data-estado=hecha]").click(),
  "?": abrirAtajos,
};

document.addEventListener("keydown", (evento) => {
  if (evento.ctrlKey || evento.metaKey || evento.altKey) return;
  const objetivo = evento.target;
  if (objetivo.closest("input, textarea, select, [contenteditable], dialog[open]")) return;
  const accion = ATAJOS[evento.key.toLowerCase()] || ATAJOS[evento.key];
  if (!accion) return;
  evento.preventDefault();
  accion();
});
