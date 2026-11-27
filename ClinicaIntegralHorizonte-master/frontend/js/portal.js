// Portal del personal: autenticación y datos reales desde el servidor Express
(function () {
  var $ = function (i) { return document.getElementById(i); };
  var ROLES = { administrador: "Administrador", medico: "Médico", recepcion: "Recepción" };

  // Dibuja una tabla usando solo textContent (previene XSS)
  function dibujarTabla(idHead, idBody, columnas, filas, textoVacio) {
    var head = $(idHead), body = $(idBody);
    head.innerHTML = ""; body.innerHTML = "";
    columnas.forEach(function (c) {
      var th = document.createElement("th"); th.textContent = c[1]; head.appendChild(th);
    });
    if (!filas.length) {
      var trv = document.createElement("tr"), tdv = document.createElement("td");
      tdv.colSpan = columnas.length; tdv.textContent = textoVacio; trv.appendChild(tdv); body.appendChild(trv);
      return;
    }
    filas.forEach(function (f) {
      var tr = document.createElement("tr");
      columnas.forEach(function (c) {
        var td = document.createElement("td");
        if (typeof c[2] === "function") { c[2](f, td); }
        else { td.textContent = f[c[0]] == null ? "" : f[c[0]]; }
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  async function pedir(url) {
    var r = await fetch(url);
    if (r.status === 401) { mostrarLogin(); return null; }
    if (!r.ok) return null;
    return r.json();
  }

  async function cambiarEstado(id, estado, u) {
    var r = await fetch("/api/citas/" + id, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ estado: estado })
    });
    if (r.status === 401) { mostrarLogin(); return; }
    cargarDatos(u);
  }

  function columnaAcciones(u) {
    return function (fila, td) {
      function boton(texto, estado) {
        var b = document.createElement("button");
        b.className = "link"; b.textContent = texto;
        b.onclick = function () { cambiarEstado(fila.id, estado, u); };
        td.appendChild(b); td.appendChild(document.createTextNode(" "));
      }
      if (fila.estado === "pendiente") boton("Confirmar", "confirmada");
      if (fila.estado !== "cancelada") boton("Cancelar", "cancelada");
    };
  }

    async function cambiarActivo(id, activo, u) {
    var r = await fetch("/api/admin/usuarios/" + id, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ activo: activo })
    });
    if (r.status === 401) { mostrarLogin(); return; }
    cargarUsuarios(u);
  }

  async function cargarUsuarios(u) {
    var data = await pedir("/api/admin/usuarios");
    if (!data) return;
    var filas = data.usuarios.map(function (x) {
      return Object.assign({}, x, { estadoTxt: x.activo ? "activo" : "inactivo" });
    });
    dibujarTabla("theadAdm", "tbodyAdm", [
      ["nombre", "Nombre"], ["correo", "Correo"], ["rol", "Rol"], ["estadoTxt", "Estado"],
      ["", "Acciones", function (fila, td) {
        if (fila.id === u.id) { td.textContent = "(tu cuenta)"; return; }
        var b = document.createElement("button");
        b.className = "link";
        b.textContent = fila.activo ? "Desactivar" : "Activar";
        b.onclick = function () { cambiarActivo(fila.id, !fila.activo, u); };
        td.appendChild(b);
      }]
    ], filas, "No hay usuarios.");
    $("admBox").classList.remove("hidden");
  }

    async function cargarBitacora() {
    var data = await pedir("/api/admin/bitacora");
    if (!data) return;
    dibujarTabla("theadBit", "tbodyBit",
      [["fecha", "Fecha"], ["evento", "Evento"], ["correo", "Usuario"], ["ip", "IP"], ["detalle", "Detalle"]],
      data.eventos, "Sin eventos registrados.");
    $("bitBox").classList.remove("hidden");
  }

  async function cargarDatos(u) {
    var data = await pedir("/api/citas");
    if (!data) { $("info").textContent = "No se pudieron cargar las citas."; return; }

    var columnas = [["fecha", "Fecha"], ["paciente", "Paciente"], ["medico", "Médico"], ["especialidad", "Servicio"], ["estado", "Estado"]];
    if (u.rol !== "recepcion") columnas.push(["motivo", "Motivo"]);
    if (u.rol !== "medico") columnas.push(["", "Acciones", columnaAcciones(u)]);
    dibujarTabla("thead", "tbody", columnas, data.citas, "No hay citas registradas.");

    if (u.rol === "medico") {
      var exp = await pedir("/api/expedientes");
      if (exp) {
        dibujarTabla("theadExp", "tbodyExp",
          [["fecha", "Fecha"], ["paciente", "Paciente"], ["descripcion", "Nota clínica"]],
          exp.expedientes, "No hay notas clínicas.");
        $("expBox").classList.remove("hidden");
      }
    }
    if (u.rol === "administrador") { cargarUsuarios(u); cargarBitacora(); }
  }

  // ============================================================
  // BUSCADOR CORREGIDO (XSS): se arma con createElement + textContent,
  // asi lo que escriba el usuario (o venga de la BD) nunca se interpreta como HTML.
  // ============================================================
  function activarBuscador() {
    $("buscBox").classList.remove("hidden");
    $("buscBtn").onclick = async function () {
      var termino = $("buscInput").value;
      var r = await fetch("/api/pacientes/buscar?nombre=" + encodeURIComponent(termino));
      var data = await r.json().catch(function () { return {}; });
      var cont = $("buscResultados");
      cont.textContent = "";
      var titulo = document.createElement("p");
      titulo.textContent = "Resultados para: " + termino;
      var lista = document.createElement("ul");
      (data.pacientes || []).forEach(function (p) {
        var li = document.createElement("li");
        li.textContent = p.nombre + " - " + p.telefono;
        lista.appendChild(li);
      });
      cont.appendChild(titulo);
      cont.appendChild(lista);
    };
  }

  function mostrarPanel(u) {
    $("loginBox").classList.add("hidden");
    $("panel").classList.remove("hidden");
    $("quien").textContent = "Sesión de " + u.nombre + " (" + (ROLES[u.rol] || u.rol) + ")";
    $("info").textContent = u.rol === "medico" ? "Perfil médico: tus citas y notas clínicas."
      : u.rol === "recepcion" ? "Perfil de recepción: agenda sin datos clínicos."
      : "Perfil de administración: agenda completa.";
    $("expBox").classList.add("hidden");
    $("admBox").classList.add("hidden");
    $("bitBox").classList.add("hidden");
    activarBuscador();
    cargarDatos(u);
  }

  function mostrarLogin() {
    $("panel").classList.add("hidden");
    $("expBox").classList.add("hidden");
    $("admBox").classList.add("hidden");
    $("bitBox").classList.add("hidden");
    $("buscBox").classList.add("hidden");
    $("loginBox").classList.remove("hidden");
    $("loginForm").reset();
  }

  function mostrarError(texto) {
    var m = $("loginMsg");
    m.textContent = texto;
    m.classList.remove("hidden");
  }

  $("loginForm").onsubmit = async function (e) {
    e.preventDefault();
    $("loginMsg").classList.add("hidden");
    try {
      var r = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ correo: $("u").value.trim(), password: $("p").value })
      });
      var data = await r.json().catch(function () { return {}; });
      if (r.ok) { mostrarPanel(data.usuario); }
      else { mostrarError(data.error || "No se pudo iniciar sesión."); }
    } catch (err) {
      mostrarError("No se pudo conectar con el servidor.");
    }
    $("p").value = "";
  };

  $("logout").onclick = async function () {
    try { await fetch("/api/logout", { method: "POST" }); } catch (err) {}
    mostrarLogin();
  };

  // Si ya hay sesión activa en el servidor, mostrar el panel directamente
  fetch("/api/perfil")
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) { if (data && data.usuario) mostrarPanel(data.usuario); })
    .catch(function () {});
})();