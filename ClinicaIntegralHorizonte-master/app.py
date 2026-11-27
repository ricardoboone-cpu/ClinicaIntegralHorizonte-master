"""Clinica Integral Horizonte - Aplicacion de LABORATORIO (Python + Flask).

ATENCION: esta version es INSEGURA A PROPOSITO. Contiene tres vulnerabilidades
para la evaluacion academica (SQL Injection, XSS, IDOR/BOLA). Usar solo en local,
con datos ficticios. NO desplegar en ningun servidor real.
"""
import logging
import os
import re
import sqlite3
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, g, jsonify, redirect, render_template, request, send_from_directory, session
from werkzeug.security import check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
RUTA_DB = os.path.join(BASE, "clinica.db")

# El sitio web (HTML/CSS/JS) vive en la carpeta frontend/ y se sirve desde la raiz
app = Flask(__name__, static_folder=os.path.join(BASE, "frontend"), static_url_path="")
# Solo para laboratorio local; en un sistema real vendria de una variable de entorno
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "clave-solo-para-laboratorio")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Strict"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)

# ---------- Registro de eventos (archivo logs/app.log + tabla bitacora) ----------
os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
logging.basicConfig(
    filename=os.path.join(BASE, "logs", "app.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
consola = logging.StreamHandler()
consola.setLevel(logging.INFO)
logging.getLogger().addHandler(consola)


def db():
    if "db" not in g:
        g.db = sqlite3.connect(RUTA_DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def cerrar_db(_exc):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def limpiar_log(valor):
    """Quita saltos de linea para que un usuario no pueda falsificar lineas en el log."""
    return str(valor).replace("\r", "\\r").replace("\n", "\\n")


def registrar(evento, detalle="", usuario=None):
    u = usuario or session.get("usuario") or {}
    ip = request.remote_addr
    detalle = limpiar_log(detalle)
    logging.info("evento=%s usuario=%s ip=%s detalle=%s", evento, limpiar_log(u.get("correo")), ip, detalle)
    try:
        db().execute(
            "INSERT INTO bitacora (evento, usuario_id, correo, ip, detalle) VALUES (?,?,?,?,?)",
            (evento, u.get("id"), u.get("correo"), ip, str(detalle)[:200]),
        )
        db().commit()
    except sqlite3.Error as e:
        logging.error("No se pudo escribir en la bitacora: %s", e)


# ---------- Limitador simple en memoria (control del avance) ----------
_intentos = defaultdict(list)


def excede_limite(clave, maximo, ventana_seg):
    ahora = time.time()
    _intentos[clave] = [t for t in _intentos[clave] if ahora - t < ventana_seg]
    return len(_intentos[clave]) >= maximo


def anotar_intento(clave):
    _intentos[clave].append(time.time())


# ---------- Autenticacion y roles ----------
def login_requerido(f):
    @wraps(f)
    def envoltura(*a, **kw):
        u = session.get("usuario")
        if not u:
            registrar("acceso_sin_sesion", request.method + " " + request.path)
            return jsonify(error="Acceso no autorizado. Inicia sesion."), 401
        actual = db().execute("SELECT rol, activo FROM usuarios WHERE id = ?", (u["id"],)).fetchone()
        if not actual or actual["activo"] != 1:
            registrar("sesion_revocada", "cuenta inactiva o eliminada")
            session.clear()
            return jsonify(error="Sesion no valida. Inicia sesion de nuevo."), 401
        session["usuario"]["rol"] = actual["rol"]  # el rol siempre sale de la base de datos
        return f(*a, **kw)
    return envoltura


def rol_requerido(*roles):
    def decorador(f):
        @wraps(f)
        @login_requerido
        def envoltura(*a, **kw):
            if session["usuario"]["rol"] not in roles:
                registrar("acceso_denegado", request.method + " " + request.path)
                return jsonify(error="No tienes permisos para realizar esta accion."), 403
            return f(*a, **kw)
        return envoltura
    return decorador


# ---------- Sitio web ----------
@app.get("/")
def inicio():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/portal")
def portal():
    return redirect("/portal.html")


# ---------- API publica ----------
@app.get("/api/health")
def health():
    return jsonify(mensaje="Servidor de Clinica Integral Horizonte funcionando", estado="Correcto")


@app.get("/api/medicos")
def medicos():
    filas = db().execute("SELECT nombre, especialidad FROM medicos ORDER BY nombre").fetchall()
    return jsonify(medicos=[dict(f) for f in filas])


# ---------- Autenticacion ----------
@app.post("/api/login")
def login():
    ip = request.remote_addr
    if excede_limite("login:" + str(ip), 10, 15 * 60):
        registrar("limite_excedido", "POST /api/login")
        return jsonify(error="Demasiados intentos. Intenta de nuevo en 15 minutos."), 429

    datos = request.get_json(silent=True) or {}
    correo = datos.get("correo")
    clave = datos.get("password")
    if not isinstance(correo, str) or not isinstance(clave, str) or not correo or not clave:
        return jsonify(error="Faltan datos obligatorios (correo y contraseña)."), 400

    correo = correo.strip().lower()
    u = db().execute("SELECT * FROM usuarios WHERE correo = ? AND activo = 1", (correo,)).fetchone()
    if not u or not check_password_hash(u["password"], clave):
        anotar_intento("login:" + str(ip))
        registrar("login_fallido", "credenciales invalidas", {"correo": correo})
        return jsonify(error="Credenciales inválidas."), 401

    session.clear()
    session.permanent = True
    session["usuario"] = {"id": u["id"], "nombre": u["nombre"], "correo": u["correo"], "rol": u["rol"]}
    registrar("login_ok", "rol: " + u["rol"])
    return jsonify(mensaje="Inicio de sesión exitoso", usuario=session["usuario"])


@app.get("/api/perfil")
@login_requerido
def perfil():
    return jsonify(usuario=session["usuario"])


@app.post("/api/logout")
def logout():
    if "usuario" in session:
        registrar("logout")
    session.clear()
    return jsonify(mensaje="Sesión cerrada correctamente.")


# ---------- Citas ----------
SERVICIOS = {"Medicina general": "Medicina general", "Pediatría": "Pediatría", "Laboratorio": "Laboratorio clínico"}
HORAS = ["09:00", "10:00", "11:00", "12:00", "16:00", "17:00", "18:00"]


@app.post("/api/citas/solicitud")
def solicitar_cita():
    ip = request.remote_addr
    if excede_limite("cita:" + str(ip), 10, 60 * 60):
        registrar("limite_excedido", "POST /api/citas/solicitud")
        return jsonify(error="Demasiadas solicitudes desde esta conexión. Intenta más tarde."), 429
    anotar_intento("cita:" + str(ip))

    d = request.get_json(silent=True) or {}
    campos = [d.get(k) for k in ("nombre", "telefono", "correo", "servicio", "fecha", "hora")]
    if any(not isinstance(v, str) for v in campos):
        return jsonify(error="Faltan datos obligatorios."), 400
    nombre, telefono, correo, servicio, fecha, hora = campos
    nombre, telefono, correo = nombre.strip(), telefono.strip(), correo.strip().lower()

    if not 3 <= len(nombre) <= 100:
        return jsonify(error="El nombre debe tener entre 3 y 100 caracteres."), 400
    if not re.fullmatch(r"[0-9 +()\-]{8,20}", telefono):
        return jsonify(error="El teléfono no es válido."), 400
    if len(correo) > 100 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", correo):
        return jsonify(error="El correo no es válido."), 400
    if servicio not in SERVICIOS:
        return jsonify(error="Servicio no válido."), 400
    if hora not in HORAS:
        return jsonify(error="Hora no válida."), 400
    try:
        dia = datetime.strptime(fecha, "%Y-%m-%d").date()
    except ValueError:
        return jsonify(error="La fecha no es válida."), 400
    if dia < date.today():
        return jsonify(error="La fecha no puede ser pasada."), 400
    if dia > date.today() + timedelta(days=90):
        return jsonify(error="Solo se agenda con un máximo de 90 días de anticipación."), 400
    if dia.weekday() == 6:
        return jsonify(error="No hay atención los domingos."), 400

    fecha_hora = f"{fecha} {hora}"
    medico = db().execute(
        """SELECT m.id FROM medicos m WHERE m.especialidad = ?
           AND NOT EXISTS (SELECT 1 FROM citas ci WHERE ci.medico_id = m.id
                           AND ci.fecha = ? AND ci.estado <> 'cancelada')
           ORDER BY m.id LIMIT 1""",
        (SERVICIOS[servicio], fecha_hora),
    ).fetchone()
    if not medico:
        return jsonify(error="Ese horario ya no está disponible. Elige otra hora u otro día."), 409

    pac = db().execute(
        "SELECT id FROM pacientes WHERE lower(nombre) = lower(?) AND lower(correo) = ?", (nombre, correo)
    ).fetchone()
    if pac:
        paciente_id = pac["id"]
    else:
        paciente_id = db().execute(
            "INSERT INTO pacientes (nombre, telefono, correo) VALUES (?,?,?)", (nombre, telefono, correo)
        ).lastrowid
    db().execute(
        "INSERT INTO citas (paciente_id, medico_id, fecha, motivo, estado) VALUES (?,?,?,?, 'pendiente')",
        (paciente_id, medico["id"], fecha_hora, "Solicitud web: " + servicio),
    )
    db().commit()
    registrar("cita_solicitada", f"{servicio} {fecha_hora}", {"correo": correo})
    return jsonify(mensaje="Solicitud registrada. Recepción la confirmará por teléfono."), 201


@app.get("/api/citas")
@rol_requerido("recepcion", "medico", "administrador")
def listar_citas():
    u = session["usuario"]
    ver_motivo = u["rol"] != "recepcion"  # recepcion no ve datos de salud
    columnas = "c.id, c.fecha, c.estado, p.nombre AS paciente, m.nombre AS medico, m.especialidad"
    if ver_motivo:
        columnas += ", c.motivo"
    sql = f"""SELECT {columnas} FROM citas c
              JOIN pacientes p ON p.id = c.paciente_id JOIN medicos m ON m.id = c.medico_id"""
    params = []
    if u["rol"] == "medico":
        sql += " WHERE m.correo = ?"
        params.append(u["correo"])
    sql += " ORDER BY c.fecha"
    filas = db().execute(sql, params).fetchall()
    return jsonify(citas=[dict(f) for f in filas])


@app.patch("/api/citas/<int:cita_id>")
@rol_requerido("recepcion", "administrador")
def actualizar_cita(cita_id):
    estado = (request.get_json(silent=True) or {}).get("estado")
    if estado not in ("confirmada", "cancelada"):
        return jsonify(error="Estado no válido."), 400
    cur = db().execute("UPDATE citas SET estado = ? WHERE id = ?", (estado, cita_id))
    db().commit()
    if cur.rowcount == 0:
        return jsonify(error="Cita no encontrada."), 404
    registrar("cita_" + estado, f"cita id {cita_id}")
    return jsonify(mensaje="Cita actualizada.")


@app.get("/api/expedientes")
@rol_requerido("medico")
def expedientes():
    filas = db().execute(
        """SELECT e.id, e.fecha, p.nombre AS paciente, e.descripcion
           FROM expedientes e JOIN pacientes p ON p.id = e.paciente_id
           JOIN medicos m ON m.id = e.medico_id
           WHERE m.correo = ? ORDER BY e.fecha DESC""",
        (session["usuario"]["correo"],),
    ).fetchall()
    return jsonify(expedientes=[dict(f) for f in filas])


# ============================================================
#SQL INJECTON
# ============================================================
@app.get("/api/pacientes/buscar")
@rol_requerido("recepcion", "medico", "administrador")
def buscar_pacientes():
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

# ============================================================
# XSS REFLEJADO - CORREGIDO (Parte 2 del equipo)
# Antes: render_template(..., termino=Markup(termino)) -> Markup desactivaba el escapado.
# Ahora: se pasa el texto tal cual y Jinja2 lo escapa solo (< se vuelve &lt;, etc.).
# Ademas se registra en la bitacora cuando alguien manda caracteres de HTML.
# ============================================================
PATRON_HTML = re.compile(r"[<>]|javascript:|on\w+\s*=", re.IGNORECASE)


@app.get("/resultados")
@login_requerido
def resultados():
    termino = request.args.get("nombre", "")
    if PATRON_HTML.search(termino):
        registrar("entrada_sospechosa", "posible XSS en /resultados: " + termino[:80])
    return render_template("resultados.html", termino=termino)


@app.after_request
def cabeceras_seguridad(resp):
    # Segunda capa de defensa: el navegador solo ejecuta scripts de nuestro propio sitio
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; object-src 'none'; "
        "base-uri 'self'; frame-ancestors 'none'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


# ============================================================
# VULNERABILIDAD 3: IDOR / BOLA — CORREGIDO (Parte 3 del equipo)
# Antes: se devolvía cualquier paciente sin validar la relación
# médico-paciente. Ahora se exige que exista al menos una nota
# clínica de ESTE médico para el paciente solicitado.
# ============================================================
@app.get("/api/pacientes/<int:paciente_id>")
@rol_requerido("medico")
def detalle_paciente(paciente_id):
    p = db().execute(
        """SELECT DISTINCT p.id, p.nombre, p.telefono, p.correo
           FROM pacientes p
           JOIN expedientes e ON e.paciente_id = p.id
           JOIN medicos m ON m.id = e.medico_id
           WHERE p.id = ? AND m.correo = ?""",
        (paciente_id, session["usuario"]["correo"]),
    ).fetchone()
    if not p:
        registrar("acceso_denegado", f"paciente id {paciente_id} sin relacion con el medico")
        return jsonify(error="No tienes permisos para ver este paciente."), 403
    notas = db().execute(
        """SELECT e.fecha, e.descripcion, m.nombre AS medico
           FROM expedientes e JOIN medicos m ON m.id = e.medico_id
           WHERE e.paciente_id = ? AND m.correo = ? ORDER BY e.fecha DESC""",
        (paciente_id, session["usuario"]["correo"]),
    ).fetchall()
    return jsonify(paciente=dict(p), notas=[dict(n) for n in notas])


# ---------- Administracion ----------
@app.get("/api/admin/usuarios")
@rol_requerido("administrador")
def admin_usuarios():
    filas = db().execute("SELECT id, nombre, correo, rol, activo FROM usuarios ORDER BY id").fetchall()
    return jsonify(usuarios=[dict(f) for f in filas])


@app.patch("/api/admin/usuarios/<int:usuario_id>")
@rol_requerido("administrador")
def admin_cambiar_usuario(usuario_id):
    activo = (request.get_json(silent=True) or {}).get("activo")
    if not isinstance(activo, bool):
        return jsonify(error="El valor de 'activo' debe ser verdadero o falso."), 400
    if usuario_id == session["usuario"]["id"]:
        return jsonify(error="No puedes cambiar el estado de tu propia cuenta."), 400
    cur = db().execute("UPDATE usuarios SET activo = ? WHERE id = ?", (1 if activo else 0, usuario_id))
    db().commit()
    if cur.rowcount == 0:
        return jsonify(error="Usuario no encontrado."), 404
    registrar("usuario_activado" if activo else "usuario_desactivado", f"usuario id {usuario_id}")
    return jsonify(mensaje="Cuenta activada." if activo else "Cuenta desactivada.")


@app.get("/api/admin/bitacora")
@rol_requerido("administrador")
def bitacora():
    filas = db().execute(
        "SELECT id, fecha, evento, correo, ip, detalle FROM bitacora ORDER BY id DESC LIMIT 100"
    ).fetchall()
    return jsonify(eventos=[dict(f) for f in filas])


if __name__ == "__main__":
    if not os.path.exists(RUTA_DB):
        raise SystemExit("Falta la base de datos. Ejecuta primero: python init_db.py")
    # Solo escucha en el propio equipo (127.0.0.1); nunca expongas esta app
    app.run(host="127.0.0.1", port=5000, debug=False)
