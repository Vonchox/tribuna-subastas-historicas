import { api, guardarToken, leerToken, loteDeLaUrl, urlDeFoto } from "./sesion.js?v=ad86026945";

const $ = (id) => document.getElementById(id);
const app = { token: leerToken(), perfil: null, elegido: loteDeLaUrl(), lote: null, lotes: [], ronda: 0, firmaLotes: "", firmaPujas: "" };
const nombres = { postor1: "Postor 1", postor2: "Postor 2" };
const estados = { borrador: "Borrador", abierta: "En subasta", cerrada: "Cerrada" };
const formato = new Intl.NumberFormat("es-EC");
const hora = new Intl.DateTimeFormat("es-EC", { hour: "2-digit", minute: "2-digit", second: "2-digit" });

function nodo(etiqueta, texto, clase) {
  const resultado = document.createElement(etiqueta);
  if (texto) resultado.textContent = texto;
  if (clase) resultado.className = clase;
  return resultado;
}

function mensaje(texto, error = false) {
  $("mensaje-sala").textContent = texto;
  $("mensaje-sala").classList.toggle("error", error);
}

function mostrarSesion() {
  const perfil = app.perfil;
  const moderador = perfil?.rol === "moderador";
  $("perfil").hidden = !perfil;
  $("perfil").textContent = perfil ? (moderador ? perfil.nombre : `${perfil.nombre} · ${formato.format(perfil.saldo)} créditos`) : "";
  $("sesion").hidden = Boolean(perfil);
  $("cerrar-sesion").hidden = !perfil;
  $("nav-gestion").hidden = !moderador;
  $("gestion").hidden = !moderador;
  if (!moderador && !$("alta-manual").hidden) cerrarAltaManual();
}

function mostrarLote(lote) {
  const abierto = lote?.estado === "abierta";
  const moderador = app.perfil?.rol === "moderador";
  $("estado-lote").className = `estado ${lote?.estado || ""}`;
  $("estado-lote").textContent = estados[lote?.estado] || "Sala de subastas";
  $("lote-numero").textContent = lote ? `Lote ${String(lote.id).padStart(2, "0")}` : "";
  $("titulo-sala").textContent = lote?.titulo || "Sala sin lotes";
  $("descripcion-lote").textContent = lote?.descripcion || "Los lotes aparecen aquí cuando moderación los registra.";
  $("pieza-foto").hidden = !lote;
  $("fuente-pieza").hidden = !lote?.fuente;
  if (lote) {
    const imagen = $("pieza-foto");
    const url = urlDeFoto(lote.imagen);
    if (imagen.src !== url) imagen.src = url;
    imagen.alt = lote.titulo;
    if (lote.fuente) $("fuente-pieza").href = lote.fuente;
  }

  $("datos-lote").hidden = !lote;
  if (lote) {
    $("precio-etiqueta").textContent = lote.estado === "cerrada" ? "Precio de cierre" : lote.lider ? "Puja líder" : "Precio base";
    $("precio").textContent = formato.format(lote.precio);
    $("lider-etiqueta").textContent = lote.estado === "cerrada" ? "Ganador" : "Líder";
    $("lider").textContent = nombres[lote.lider] || "Sin ofertas";
    $("minimo-etiqueta").textContent = abierto ? "Puja mínima" : "Incremento";
    $("minimo").textContent = `${formato.format(abierto ? lote.minimo : lote.incremento)} créditos`;
  }

  const puedePujar = abierto && app.perfil?.rol === "postor";
  $("puja-form").hidden = !puedePujar;
  $("entrar-puja").hidden = !abierto || Boolean(app.perfil);
  if (abierto) $("entrar-puja").href = `./login.html?lote=${lote.id}`;
  $("acciones-moderacion").hidden = !moderador || !lote || lote.estado === "cerrada";
  $("abrir-lote").hidden = lote?.estado !== "borrador";
  $("cerrar-lote").hidden = !abierto;
  if (puedePujar) {
    const monto = $("monto");
    monto.min = lote.minimo;
    if (monto.dataset.lote !== String(lote.id)) {
      monto.dataset.lote = lote.id;
      monto.value = lote.minimo;
    } else if (document.activeElement !== monto && Number(monto.value) < lote.minimo) {
      monto.value = lote.minimo;
    }
  }
}

function mostrarPujas(lote) {
  const historial = lote?.historial || [];
  const firma = `${lote?.id || ""}:${historial.map(({ id }) => id).join(",")}`;
  if (firma === app.firmaPujas) return;
  app.firmaPujas = firma;
  $("cuenta-pujas").textContent = `${historial.length} ${historial.length === 1 ? "puja" : "pujas"}`;
  const filas = historial.map((puja) => {
    const li = nodo("li");
    const fecha = nodo("time", hora.format(new Date(puja.fecha)));
    fecha.dateTime = puja.fecha;
    li.append(nodo("span", nombres[puja.postor] || puja.postor), fecha, nodo("strong", `${formato.format(puja.monto)} créditos`));
    return li;
  });
  if (!filas.length) filas.push(nodo("li", "Todavía no hay pujas para este lote.", "vacio"));
  $("historial").replaceChildren(...filas);
}

function tarjeta({ titulo, imagen }, texto, evento) {
  const boton = nodo("button", "", "tarjeta");
  boton.type = "button";
  const foto = nodo("img");
  foto.alt = "";
  foto.src = urlDeFoto(imagen);
  foto.loading = "lazy";
  boton.append(foto, nodo("strong", titulo), nodo("span", texto, "dato"));
  boton.addEventListener("click", evento);
  const li = nodo("li");
  li.append(boton);
  return { li, boton };
}

function mostrarLotes() {
  const firma = JSON.stringify([app.lote?.id, app.lotes.map(lote => [lote.id, lote.estado])]);
  if (firma === app.firmaLotes) return;
  app.firmaLotes = firma;
  const filas = app.lotes.map((lote) => {
    const { li, boton } = tarjeta(lote, `${estados[lote.estado]} · Base ${formato.format(lote.base)}`, () => {
      app.elegido = lote.id;
      mensaje("");
      refrescar().catch(falloVisible);
      $("sala").focus();
    });
    boton.setAttribute("aria-pressed", String(lote.id === app.lote?.id));
    return li;
  });
  if (!filas.length) filas.push(nodo("li", "Todavía no hay lotes registrados.", "vacio"));
  $("lista-lotes").replaceChildren(...filas);
}

async function refrescar() {
  const ronda = ++app.ronda;
  const token = leerToken();
  if (app.token !== token) {
    app.token = token;
    app.perfil = null;
  }
  const perfil = token ? api("/api/perfil", { token }).catch((error) => {
    if (error.estado === 401) return null;
    return undefined;
  }) : Promise.resolve(null);
  const [lotes, cuenta] = await Promise.all([api("/api/lotes"), perfil]);
  const elegido = lotes.find(lote => lote.id === app.elegido) || lotes.find(lote => lote.estado === "abierta") || lotes[0];
  const lote = elegido ? await api(`/api/lotes/${elegido.id}`) : null;
  if (ronda !== app.ronda) return;
  const rolAnterior = app.perfil?.rol;
  if (token === app.token && cuenta !== undefined) {
    app.perfil = cuenta;
    if (token && !cuenta) {
      guardarToken("");
      app.token = "";
      mensaje("Tu sesión terminó. Inicia sesión de nuevo para continuar.");
    }
  }
  app.lotes = lotes;
  app.lote = lote;
  mostrarSesion();
  mostrarLote(lote);
  mostrarPujas(lote);
  mostrarLotes();
  if (app.perfil?.rol === "moderador" && rolAnterior !== "moderador") {
    cargarCatalogo().catch(error => { $("fuente-catalogo").textContent = error.message; });
    if (location.hash === "#gestion") $("gestion").scrollIntoView();
  }
}

function dialogo(titulo, contenido) {
  $("dialogo-titulo").textContent = titulo;
  $("dialogo-cuerpo").replaceChildren(contenido);
  if (!$("dialogo").open) $("dialogo").showModal();
  contenido.querySelector("input, textarea, button")?.focus();
}

function campo(form, etiqueta, nombre, tipo, propiedades = {}) {
  const label = nodo("label", etiqueta);
  const input = nodo(tipo === "textarea" ? "textarea" : "input");
  if (tipo !== "textarea") input.type = tipo;
  input.name = nombre;
  input.required = true;
  Object.assign(input, propiedades);
  label.append(input);
  form.append(label);
  return input;
}

function formulario() {
  return nodo("form", "", "formulario");
}

function enviar(form, etiqueta, accion) {
  const error = nodo("p", "", "error-formulario");
  error.setAttribute("role", "alert");
  const enviar = nodo("button", etiqueta, "boton azul");
  enviar.type = "submit";
  form.append(error, enviar);
  form.addEventListener("submit", async evento => {
    evento.preventDefault();
    enviar.disabled = true;
    error.textContent = "";
    try { await accion(new FormData(form)); }
    catch (fallo) { error.textContent = fallo.message; }
    finally { enviar.disabled = false; }
  });
}

async function cambiarLote(lote, texto) {
  app.elegido = lote.id;
  $("dialogo").close();
  mensaje(texto);
  $("sala").focus();
  await refrescar().catch(falloVisible);
}

function condiciones(form) {
  campo(form, "Precio base en créditos", "base", "number", { min: 1, max: 100000, value: "100" });
  campo(form, "Incremento mínimo", "incremento", "number", { min: 1, max: 100000, value: "10" });
}

function cerrarAltaManual() {
  $("alta-manual").hidden = true;
  $("alta-manual").replaceChildren();
  $("nuevo-lote").setAttribute("aria-expanded", "false");
}

function nuevoLote() {
  if (!$("alta-manual").hidden) {
    cerrarAltaManual();
    return;
  }
  const form = formulario();
  const titulo = campo(form, "Título", "titulo", "text", { minLength: 3, maxLength: 100 });
  campo(form, "Descripción", "descripcion", "textarea", { minLength: 8, maxLength: 500 });
  campo(form, "Foto JPG, PNG o WebP (hasta 4 MB)", "foto", "file", { accept: "image/jpeg,image/png,image/webp" });
  condiciones(form);
  enviar(form, "Guardar borrador", async datos => {
    const lote = await api("/api/lotes/manual", { metodo: "POST", datos });
    cerrarAltaManual();
    await cambiarLote(lote, `Se creó el lote #${lote.id} con su foto.`);
  });
  $("alta-manual").replaceChildren(nodo("h3", "Nuevo lote con foto"), form);
  $("alta-manual").hidden = false;
  $("nuevo-lote").setAttribute("aria-expanded", "true");
  titulo.focus();
}

function importarLote(ficha) {
  const form = formulario();
  form.append(nodo("p", `${ficha.fecha} · ${ficha.procedencia}. ${ficha.historia}`, "nota"));
  const fuente = nodo("a", "Consultar la ficha en el museo");
  fuente.href = ficha.fuente;
  fuente.target = "_blank";
  fuente.rel = "noreferrer";
  form.append(fuente);
  condiciones(form);
  enviar(form, "Importar como borrador", async datos => {
    const lote = await api("/api/lotes/catalogo", { metodo: "POST", datos: {
      ficha_id: ficha.id, base: Number(datos.get("base")), incremento: Number(datos.get("incremento")),
    } });
    await cambiarLote(lote, `Se importó el lote #${lote.id} desde el catálogo.`);
  });
  dialogo(`Importar ${ficha.titulo}`, form);
}

async function cargarCatalogo(actualizar = false) {
  $("actualizar-catalogo").disabled = true;
  if (actualizar) $("fuente-catalogo").textContent = "Consultando la colección del Museo de Arte de Cleveland…";
  try {
    const { articulos, origen } = await api(`/api/catalogo?actualizar=${actualizar}`);
    const texto = {
      cleveland: "Fichas verificadas con la API del Museo de Arte de Cleveland.",
      parcial: "La API verificó parte del catálogo. Las demás fichas están disponibles desde la copia local.",
      respaldo: "Catálogo del Museo de Arte de Cleveland disponible desde la copia local.",
    };
    $("fuente-catalogo").textContent = texto[origen];
    $("lista-catalogo").replaceChildren(...articulos.map(ficha => tarjeta(ficha, `${ficha.fecha} · Importar`, () => importarLote(ficha)).li));
  } finally {
    $("actualizar-catalogo").disabled = false;
  }
}

function falloVisible(error) { mensaje(error.message, true); }

async function gestionar(accion) {
  if (!app.lote) return;
  const lote = app.lote;
  const form = formulario();
  const cerrar = accion === "cerrar";
  form.append(nodo("p", cerrar ? "Se confirma el ganador y se descuentan sus créditos. Si el lote queda sin pujas, se cierra sin adjudicación." : "El lote quedará disponible para que los postores hagan ofertas.", "nota"));
  enviar(form, cerrar ? "Confirmar cierre" : "Confirmar apertura", async () => {
    const actualizado = await api(`/api/lotes/${lote.id}/${accion}`, { metodo: "POST" });
    await cambiarLote(actualizado, cerrar ? "Lote cerrado. El historial conserva el resultado." : "Lote abierto. Los postores ya pueden pujar.");
  });
  dialogo(`${cerrar ? "Cerrar" : "Abrir"} lote #${lote.id}`, form);
}

$("cerrar-sesion").addEventListener("click", () => {
  guardarToken("");
  app.perfil = null;
  app.token = "";
  app.ronda++;
  $("lista-catalogo").replaceChildren();
  mostrarSesion();
  mostrarLote(app.lote);
  mensaje("Sesión cerrada.");
});
$("cerrar-dialogo").addEventListener("click", () => $("dialogo").close());
$("nuevo-lote").addEventListener("click", nuevoLote);
$("actualizar-catalogo").addEventListener("click", () => cargarCatalogo(true).catch((error) => {
  $("fuente-catalogo").textContent = error.message;
}));
$("abrir-lote").addEventListener("click", () => gestionar("abrir"));
$("cerrar-lote").addEventListener("click", () => gestionar("cerrar"));
for (const id of ["inicio", "navegar-sala", "volver-sala"]) $(id).addEventListener("click", () => {
  app.elegido = null;
  mensaje("");
  refrescar().catch(falloVisible);
});

$("puja-form").addEventListener("submit", async evento => {
  evento.preventDefault();
  const formulario = evento.currentTarget;
  const boton = formulario.querySelector("button");
  const monto = Number($("monto").value);
  const lote = app.lote;
  if (!lote) return;
  boton.disabled = true;
  mensaje("");
  try {
    await api(`/api/lotes/${lote.id}/pujas`, { metodo: "POST", datos: { monto } });
    mensaje(`Puja de ${formato.format(monto)} créditos registrada en el lote #${lote.id}.`);
  } catch (error) {
    falloVisible(error);
  } finally {
    await refrescar().catch(falloVisible);
    boton.disabled = false;
  }
});

refrescar().catch(falloVisible);
setInterval(() => { if (!document.hidden) refrescar().catch(falloVisible); }, 3500);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refrescar().catch(falloVisible); });
window.addEventListener("pageshow", evento => { if (evento.persisted) refrescar().catch(falloVisible); });
