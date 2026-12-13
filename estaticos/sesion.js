const claveSesion = "tribuna.historica.pages.sesion";
const servidorApi = "https://promotions-heavily-substance-consistent.trycloudflare.com";

export function urlDeFoto(ruta) {
  return ruta.startsWith("/api/") ? new URL(ruta, servidorApi).href : new URL(ruta.slice(1), new URL("../", import.meta.url)).href;
}

export function leerToken() {
  return sessionStorage.getItem(claveSesion) || "";
}

export function guardarToken(token) {
  if (token) sessionStorage.setItem(claveSesion, token);
  else sessionStorage.removeItem(claveSesion);
}

export function loteDeLaUrl() {
  const lote = new URLSearchParams(location.search).get("lote");
  const numero = Number(lote);
  return Number.isSafeInteger(numero) && numero > 0 ? numero : null;
}

export async function api(ruta, { metodo = "GET", datos, token = leerToken() } = {}) {
  const headers = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  let body = datos;
  if (datos && !(datos instanceof FormData) && !(datos instanceof URLSearchParams)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(datos);
  }
  const respuesta = await fetch(new URL(ruta, servidorApi), { method: metodo, headers, body, cache: "no-store" });
  const resultado = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const mensaje = typeof resultado?.detail === "string" ? resultado.detail : "El servicio no pudo completar la solicitud.";
    throw Object.assign(new Error(mensaje), { estado: respuesta.status });
  }
  return resultado;
}
