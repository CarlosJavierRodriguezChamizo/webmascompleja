// Todas las llamadas a /api pasan por aquí. Si la API pide PIN (401), se solicita y se guarda.
const CLAVE_PIN = "gestor.pin";

function leerPin() {
  try {
    return localStorage.getItem(CLAVE_PIN) || "";
  } catch {
    return "";
  }
}

function guardarPin(pin) {
  try {
    localStorage.setItem(CLAVE_PIN, pin);
  } catch {
    // Sin localStorage el PIN se pedirá en cada recarga.
  }
}

let pinEnMemoria = leerPin();

async function api(metodo, ruta, cuerpo, reintento = true) {
  const cabeceras = {};
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
  if (pinEnMemoria) cabeceras["X-App-Pin"] = pinEnMemoria;

  const respuesta = await fetch(`/api${ruta}`, {
    method: metodo,
    headers: cabeceras,
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });

  if (respuesta.status === 401 && reintento) {
    const pin = window.prompt("Introduce el PIN de la app:");
    if (pin) {
      pinEnMemoria = pin;
      guardarPin(pin);
      return api(metodo, ruta, cuerpo, false);
    }
  }
  if (!respuesta.ok) {
    let detalle = `Error ${respuesta.status}`;
    try {
      const datos = await respuesta.json();
      if (typeof datos.detail === "string") detalle = datos.detail;
      else if (Array.isArray(datos.detail)) detalle = "Datos no válidos";
    } catch {
      // respuesta sin JSON
    }
    throw new Error(detalle);
  }
  return respuesta.status === 204 ? null : respuesta.json();
}
