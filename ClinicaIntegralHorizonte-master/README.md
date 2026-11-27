# Clínica Integral Horizonte — Laboratorio de seguridad (Python + Flask)

> **Esta aplicación es un laboratorio de seguridad.** Conserva SQL Injection e IDOR/BOLA
> para el proyecto final de Ciberseguridad. Úsala solo en tu equipo, con datos ficticios.
> El XSS de la Parte 2 ya está corregido en esta versión.

Sitio web completo de la clínica (inicio, servicios, médicos, citas, contacto y portal del
personal) servido por Flask. El diseño está en `frontend/`; la lógica en `app.py`.

## Instalación y ejecución (Windows PowerShell)

```
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python init_db.py
python app.py
```

Abre `http://127.0.0.1:5000` (portal del personal: `http://127.0.0.1:5000/portal.html`).
Deja esa ventana abierta mientras pruebas; Ctrl+C apaga el servidor.
En macOS/Linux: `source venv/bin/activate` y `python3`.
Si PowerShell bloquea el activado: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Cuentas de prueba (ficticias)

| Rol | Correo | Contraseña |
|---|---|---|
| Recepción | recepcion@clinica.com | RecepcionClinica2026! |
| Médico (Dr. Carlos Ramírez) | medico@clinica.com | MedicoClinica2026! |
| Administrador | admin@clinica.com | AdminClinica2026! |

## Endpoints

| Endpoint | Acceso |
|---|---|
| `GET /api/health`, `GET /api/medicos` | Público |
| `POST /api/citas/solicitud` | Público (formulario de citas) |
| `POST /api/login`, `POST /api/logout`, `GET /api/perfil` | Sesión |
| `GET /api/citas`, `PATCH /api/citas/<id>` | Recepción, médico, administrador (PATCH: recepción y administrador) |
| `GET /api/expedientes` | Médico (solo los suyos) |
| `GET /api/pacientes/buscar?nombre=` | Recepción, médico, administrador (**SQLi**) |
| `GET /resultados?nombre=` y buscador del portal | Sesión (salida escapada y mostrada como texto) |
| `GET /api/pacientes/<id>` | Médico (**IDOR/BOLA**) |
| `GET /api/admin/usuarios`, `PATCH /api/admin/usuarios/<id>`, `GET /api/admin/bitacora` | Administrador |

Los eventos se guardan en la tabla `bitacora` y en `logs/app.log`.

## Vulnerabilidades

| # | Vulnerabilidad | Dónde | Integrante |
|---|---|---|---|
| 1 | SQL Injection | función `buscar_pacientes` en `app.py` | Parte 1 |
| 2 | XSS reflejado | Corregido: `resultados` en `app.py` y buscador en `frontend/js/portal.js` | Parte 2 |
| 3 | IDOR / BOLA | función `detalle_paciente` en `app.py` (ej.: el Dr. Carlos abre `/api/pacientes/2`) | Parte 3 |

## Parte 2 — XSS reflejado y análisis de registros

### Análisis y componente afectado

El parámetro `nombre` de `GET /resultados` se reflejaba en `templates/resultados.html`.
Antes, `Markup(termino)` desactivaba el escape automático de Jinja, por lo que texto
ingresado podía interpretarse como HTML. En el buscador del portal, `frontend/js/portal.js`
concatenaba el término y los nombres de pacientes en una cadena asignada a `innerHTML`.
Ambos casos eran sinks de XSS reflejado/DOM XSS.

Código vulnerable de referencia (versión anterior):

```python
from markupsafe import Markup

termino = request.args.get("nombre", "")
return render_template("resultados.html", termino=Markup(termino))
```

```javascript
var html = "<p>Resultados para: " + termino + "</p><ul>";
(data.pacientes || []).forEach(function (p) {
  html += "<li>" + p.nombre + " - " + p.telefono + "</li>";
});
$("buscResultados").innerHTML = html + "</ul>";
```

### Corrección y verificación

El endpoint ahora pasa una cadena normal a Jinja, que escapa HTML automáticamente.
El buscador crea elementos con `document.createElement` y coloca entradas con `textContent`.
Además, el servidor registra solicitudes a `/resultados` que contienen `<` o `>` como
`entrada_sospechosa`, guardando únicamente la longitud y no el contenido potencialmente
peligroso o sensible. La salida escapada evita ejecución; el registro es una señal para
investigar, no un sustituto de la corrección.

Pruebas automatizadas (no requieren reconstruir la base de datos normal):

```powershell
python -m unittest test_xss_logs.py
```

Las pruebas envían `<script>alert('XSS')</script>` y comprueban que la respuesta contiene
el texto escapado, que no contiene la etiqueta ejecutable y que la bitácora registra la
señal sin almacenar la entrada. También comprueban una búsqueda de más de 100 caracteres:
se rechaza con HTTP 400 y genera `entrada_invalida`.

### Evidencias para la entrega

- **Antes:** la entrega actual ya está corregida y no incluye una captura previa. Para
  obtenerla, usa una copia local separada, reconstruye allí los dos fragmentos vulnerables
  de arriba, inicia sesión y abre `/resultados?nombre=%3Cscript%3Ealert%28%27XSS%27%29%3C%2Fscript%3E`.
  Como prueba inocua, usa ese texto solo en `127.0.0.1`; en la versión vulnerable el navegador
  mostraría una alerta. Captura la ventana y descarta la copia vulnerable; no publiques esa
  instancia ni uses datos reales.
- **Código corregido:** captura los cambios de `resultados` en `app.py` y del buscador en
  `frontend/js/portal.js`; los fragmentos de referencia están arriba y la prueba automatizada
  valida el escape.
- **Después:** con sesión iniciada, abre `/resultados?nombre=%3Cscript%3Ealert%28%27XSS%27%29%3C%2Fscript%3E`.
  La cadena debe aparecer como texto, sin alerta. En el buscador del portal, prueba el mismo
  texto y confirma que no se interpreta como HTML.
- **Registros:** abre `logs/app.log` para los eventos de ejecución o la bitácora como
  administrador desde el portal. La prueba genera `entrada_sospechosa` para el intento
  anterior y `entrada_invalida` para una búsqueda demasiado larga. Un fragmento generado
  con datos de prueba está en `evidencias/parte2-registros.txt`.

Los registros muestran evento, usuario disponible, IP y un detalle acotado. `entrada_sospechosa`
permite correlacionar una solicitud con la hora, cuenta e IP sin copiar el payload al log;
`entrada_invalida` muestra un parámetro fuera del límite validado. Esos datos ayudan a
detectar patrones, investigar cuándo y desde dónde se originó una solicitud y revisar si se
repiten. La IP puede corresponder a un proxy y no identifica por sí sola a una persona.

## Corrección de SQL Injection (Parte 1)

En `buscar_pacientes`, reemplaza el cuerpo por:

```python
nombre = request.args.get("nombre", "")
if len(nombre) > 100:
    registrar("entrada_invalida", "busqueda demasiado larga")
    return jsonify(error="Parametro de busqueda no valido."), 400
try:
    filas = db().execute(
        "SELECT id, nombre, telefono, correo FROM pacientes WHERE nombre LIKE ?",
        (f"%{nombre}%",),
    ).fetchall()
    return jsonify(pacientes=[dict(f) for f in filas])
except sqlite3.Error as e:
    logging.error("Error SQL en /api/pacientes/buscar: %s", e)
    return jsonify(error="No se pudo realizar la busqueda."), 500
```

Reinicia con `python app.py` y repite las pruebas.

## Antes de corregir

Guarda la versión vulnerable:
`git add . && git commit -m "Version vulnerable" && git tag vulnerable`.
Cada integrante puede volver al "antes" con `git checkout vulnerable`.
