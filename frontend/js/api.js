// Todas las llamadas a /api pasan por aquí.
async function apiGet(ruta) {
  const respuesta = await fetch(`/api${ruta}`);
  if (!respuesta.ok) throw new Error(`Error ${respuesta.status} en ${ruta}`);
  return respuesta.json();
}
