// Todas las llamadas a /api pasan por aquí. Si la API pide PIN (401), se solicita y se guarda.
const CLAVE_PIN = "gestor.pin";

const CAMPOS = {
  titulo: "el título",
  nombre: "el nombre",
  texto: "el texto",
  prioridad: "la prioridad",
  fecha_limite: "la fecha límite",
  area_id: "el área",
  descripcion: "la descripción",
};

function leerPin() {
  try {
    return localStorage.getItem(CLAVE_PIN) || "";
  } catch {
    return "";
  }
}

function guardarPin(pin) {
  try {
    if (pin) localStorage.setItem(CLAVE_PIN, pin);
    else localStorage.removeItem(CLAVE_PIN);
  } catch {
    // Sin localStorage el PIN se pedirá en cada recarga.
  }
}

let pinEnMemoria = leerPin();
let peticionDePin = null; // un solo aviso de PIN aunque fallen varias peticiones a la vez

function pedirPin() {
  if (!peticionDePin) {
    peticionDePin = Promise.resolve().then(() => {
      const pin = window.prompt("Introduce el PIN de la app:") || "";
      pinEnMemoria = pin;
      guardarPin(pin);
      setTimeout(() => (peticionDePin = null), 0);
      return pin;
    });
  }
  return peticionDePin;
}

function mensajeValidacion(errores) {
  // FastAPI devuelve [{loc: ["body", "titulo"], msg: "...", type: "..."}]
  const primero = errores[0] || {};
  const campo = CAMPOS[(primero.loc || []).at(-1)] || "un campo";
  if (primero.type === "string_too_long") return `Revisa ${campo}: es demasiado largo.`;
  if (primero.type === "string_too_short" || primero.type === "missing") return `Falta ${campo}.`;
  return `Revisa ${campo}: el valor no es válido.`;
}

const MENSAJES_ESTADO = {
  404: "No se ha encontrado: puede que se haya borrado. Recarga la página.",
  500: "Error interno del servidor. Mira la terminal donde corre uvicorn.",
};

async function api(metodo, ruta, cuerpo, reintento = true) {
  const cabeceras = {};
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
  const pinUsado = pinEnMemoria;
  if (pinUsado) cabeceras["X-App-Pin"] = pinUsado;

  let respuesta;
  try {
    respuesta = await fetch(`/api${ruta}`, {
      method: metodo,
      headers: cabeceras,
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    });
  } catch {
    throw new Error("No hay conexión con el servidor. ¿Sigue arrancado uvicorn?");
  }

  if (respuesta.status === 401) {
    if (reintento) {
      // Si otra petición ya obtuvo un PIN nuevo, se reutiliza; si no, se pide una sola vez.
      const pin = pinEnMemoria !== pinUsado ? pinEnMemoria : await pedirPin();
      if (pin) return api(metodo, ruta, cuerpo, false);
    } else if (pinEnMemoria === pinUsado) {
      pinEnMemoria = "";
      guardarPin("");
    }
    throw new Error("PIN incorrecto o ausente. Recarga la página para volver a intentarlo.");
  }
  if (!respuesta.ok) {
    let detalle = MENSAJES_ESTADO[respuesta.status] || `Error ${respuesta.status}`;
    try {
      const datos = await respuesta.json();
      if (typeof datos.detail === "string") detalle = datos.detail;
      else if (Array.isArray(datos.detail)) detalle = mensajeValidacion(datos.detail);
    } catch {
      // respuesta sin JSON
    }
    throw new Error(detalle);
  }
  return respuesta.status === 204 ? null : respuesta.json();
}
