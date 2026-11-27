// Equipo médico: se obtiene de la base de datos a través de la API
(function () {
  var cont = document.getElementById("equipo");

  function iniciales(nombre) {
    var p = nombre.replace(/^(Dra?|Q\.F\.B)\.\s*/i, "").trim().split(/\s+/).filter(Boolean);
    return ((p[0] || "").charAt(0) + (p.length > 1 ? p[p.length - 1].charAt(0) : "")).toUpperCase();
  }

  function mensaje(texto) {
    cont.innerHTML = "";
    var p = document.createElement("p"); p.textContent = texto; cont.appendChild(p);
  }

  fetch("/api/medicos")
    .then(function (r) { if (!r.ok) throw new Error(); return r.json(); })
    .then(function (data) {
      cont.innerHTML = "";
      if (!data.medicos.length) { mensaje("No hay personal registrado."); return; }
      data.medicos.forEach(function (m) {
        var card = document.createElement("div"); card.className = "card";
        var av = document.createElement("div"); av.className = "avatar"; av.textContent = iniciales(m.nombre);
        var h = document.createElement("h3"); h.textContent = m.nombre;
        var p = document.createElement("p"); p.textContent = m.especialidad;
        card.appendChild(av); card.appendChild(h); card.appendChild(p);
        cont.appendChild(card);
      });
    })
    .catch(function () { mensaje("No se pudo cargar el equipo médico."); });
})();