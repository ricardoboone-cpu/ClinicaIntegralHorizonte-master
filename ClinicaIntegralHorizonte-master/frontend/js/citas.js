// Citas: la solicitud se envía al servidor (sin localStorage)
(function () {
  var $ = function (i) { return document.getElementById(i); };
  var f = $("citaForm"), m = $("msg");

  function fechaEn(dias) {
    var d = new Date(); d.setDate(d.getDate() + dias);
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  $("cf").min = fechaEn(0);
  $("cf").max = fechaEn(90);

  function aviso(clase, texto) { m.className = "msg " + clase; m.textContent = texto; }

  f.onsubmit = async function (e) {
    e.preventDefault();
    if (new Date($("cf").value + "T00:00").getDay() === 0) {
      aviso("err", "No hay atención los domingos. Elige de lunes a sábado."); return;
    }
    var btn = f.querySelector("button[type=submit]");
    btn.disabled = true;
    try {
      var r = await fetch("/api/citas/solicitud", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nombre: $("cn").value.trim(), telefono: $("ct").value.trim(), correo: $("ce").value.trim(),
          servicio: $("cs").value, fecha: $("cf").value, hora: $("ch").value
        })
      });
      var data = await r.json().catch(function () { return {}; });
      if (r.ok) { aviso("good", data.mensaje); f.reset(); }
      else { aviso("err", data.error || "No se pudo registrar la solicitud."); }
    } catch (err) {
      aviso("err", "No se pudo conectar con el servidor.");
    }
    btn.disabled = false;
  };
})();