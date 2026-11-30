// Renderizado: siempre textContent/createElement, nunca innerHTML con datos.
async function comprobarApi() {
  const estado = document.getElementById("estado");
  try {
    const datos = await apiGet("/health");
    estado.textContent = datos.ok ? "OK" : "con errores";
  } catch {
    estado.textContent = "sin conexión";
  }
}

comprobarApi();
