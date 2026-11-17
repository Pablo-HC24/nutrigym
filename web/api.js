// Cliente de la API REST de NutriGym. Lo usan todas las pantallas.
// El token de sesión se guarda en el navegador (localStorage) y viaja en la
// cabecera Authorization de cada petición protegida.

const Sesion = {
  token: () => localStorage.getItem("nutrigym_token"),
  guardar: (token) => localStorage.setItem("nutrigym_token", token),
  borrar: () => localStorage.removeItem("nutrigym_token"),
};

async function pedirApi(metodo, ruta, cuerpo) {
  const opciones = { method: metodo, headers: { "Content-Type": "application/json" } };
  const token = Sesion.token();
  if (token) opciones.headers.Authorization = `Bearer ${token}`;
  if (cuerpo !== undefined) opciones.body = JSON.stringify(cuerpo);

  let respuesta;
  try {
    respuesta = await fetch(ruta, opciones);
  } catch {
    return { ok: false, estado: 0, datos: { mensaje: "No hay conexión con el servidor.", campos: {} } };
  }
  const datos = await respuesta.json().catch(() => ({ mensaje: "Respuesta no válida del servidor.", campos: {} }));
  return { ok: respuesta.ok, estado: respuesta.status, datos };
}

// Pantallas privadas: sin token se vuelve al inicio de sesión.
function exigirSesion() {
  if (!Sesion.token()) {
    window.location.replace("index.html");
    return false;
  }
  return true;
}

// Si la API dice 401 (sesión cerrada o vencida), se limpia y se vuelve al login.
function manejarSesionVencida(resultado) {
  if (resultado.estado === 401) {
    Sesion.borrar();
    window.location.replace("index.html?vencida=1");
    return true;
  }
  return false;
}

async function cerrarSesion() {
  await pedirApi("POST", "/api/auth/logout");
  Sesion.borrar();
  window.location.replace("index.html?salio=1");
}

// ---------- ayudas para mostrar mensajes ----------

function mostrarAviso(elemento, tipo, mensaje) {
  elemento.className = `aviso ${tipo} visible`;
  elemento.textContent = mensaje;
}

function ocultarAviso(elemento) {
  elemento.className = "aviso";
  elemento.textContent = "";
}

function limpiarErroresCampos(formulario) {
  formulario.querySelectorAll(".campo.invalido").forEach((c) => c.classList.remove("invalido"));
}

// `campos` viene de la API: { nombre_del_campo: "mensaje" }
function marcarErroresCampos(formulario, campos) {
  for (const [nombre, mensaje] of Object.entries(campos || {})) {
    const campo = formulario.querySelector(`[data-campo="${nombre}"]`);
    if (!campo) continue;
    campo.classList.add("invalido");
    const texto = campo.querySelector(".error-campo");
    if (texto) texto.textContent = mensaje;
  }
}
