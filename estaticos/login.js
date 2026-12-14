import { api, guardarToken, loteDeLaUrl } from "./sesion.js?v=ad86026945";

const form = document.getElementById("formulario-acceso");
const usuario = document.getElementById("usuario");
const clave = document.getElementById("clave");
const verClave = document.getElementById("ver-clave");
const enviar = document.getElementById("enviar-acceso");
const estado = document.getElementById("estado-acceso");
const demos = [...document.querySelectorAll("[data-demo]")];

function avisar(texto, tipo = "") {
  estado.textContent = texto;
  estado.dataset.tipo = tipo;
}

function actualizarCuenta() {
  for (const boton of demos) {
    const nombre = boton.dataset.demo;
    boton.setAttribute("aria-pressed", String(!boton.hidden && usuario.value === nombre && clave.value === `${nombre}-demo`));
  }
  avisar("");
}

verClave.addEventListener("click", () => {
  const mostrar = clave.type === "password";
  clave.type = mostrar ? "text" : "password";
  verClave.textContent = mostrar ? "Ocultar" : "Mostrar";
});

form.addEventListener("input", actualizarCuenta);
for (const boton of demos) {
  boton.addEventListener("click", () => {
    usuario.value = boton.dataset.demo;
    clave.value = `${usuario.value}-demo`;
    actualizarCuenta();
    avisar(`Cuenta ${usuario.value} seleccionada.`);
    enviar.focus();
  });
}

api("/api/acceso", { token: "" }).then(({ cuentas_demo: cuentas }) => {
  for (const boton of demos) boton.hidden = !cuentas.includes(boton.dataset.demo);
  document.getElementById("cuentas-demo").hidden = demos.every(boton => boton.hidden);
}).catch(() => {});

form.addEventListener("submit", async evento => {
  evento.preventDefault();
  enviar.disabled = true;
  avisar("Comprobando credenciales…");
  try {
    const datos = new URLSearchParams({ username: usuario.value.trim(), password: clave.value });
    const sesion = await api("/token", { metodo: "POST", datos, token: "" });
    const perfil = await api("/api/perfil", { token: sesion.access_token });
    guardarToken(sesion.access_token);
    const lote = loteDeLaUrl();
    const destino = perfil.rol === "moderador" ? "./#gestion" : lote ? `./?lote=${lote}#sala` : "./#sala";
    location.replace(destino);
  } catch (error) {
    avisar(error.estado === 401 ? "El usuario o la contraseña son incorrectos." : "No se pudo iniciar sesión. Inténtalo de nuevo.", "error");
    enviar.disabled = false;
  }
});
